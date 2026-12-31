from collections import Counter
from datetime import date
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from heatmap import github as gh, changeHeatmap
from heatmap.layout import plan, normalize, LIMIT
from heatmap.history import build, git, inspect, transact, PREFIX


class Writer(TestCase):
    def setUp(self):
        self.first, self.last = date(2020, 1, 1), date(2020, 12, 31)
        self.p = plan(2020, "hello world", {}, self.first, self.last)

    def test_shape(self):
        self.assertEqual(len(self.p.pixels), self.p.commits)
        self.assertGreaterEqual(self.p.width, 48)
        self.assertEqual(self.p.noise, 0)
        self.assertEqual(normalize("I ❤️ code"), "I ♥ CODE")
        for invalid in ("", "x"*14, "🐞", "M"*13):
            with self.assertRaises(ValueError):
                plan(2020, invalid, {}, self.first, self.last)

    def test_leap_and_dense(self):
        counts = {d: 17 for d in self.p.pixels}
        dense = plan(2020, "OTHER", counts, self.first, self.last)
        self.assertLessEqual(dense.commits, LIMIT)
        for d, n in dense.additions.items():
            self.assertEqual(n + counts.get(d, 0), dense.target)
            self.assertEqual(d.year, 2020)
        with self.assertRaises(ValueError):
            plan(2020, "WORLD", {}, self.first, date(2020, 1, 8))

    def test_boundaries(self):
        user = dict(id=gh.USER_ID, login=gh.OWNER)
        repo = dict(id=gh.REPO_ID, owner=dict(id=gh.USER_ID, type="User"),
                    full_name=gh.FULL, private=False, visibility="public", fork=False,
                    archived=False, disabled=False, default_branch="main", clone_url=gh.URL+".git")
        gh.validate(user, repo)
        for k, v in dict(id=777, owner=dict(id=1, type="Organization"), private=True,
                         visibility="private", fork=True, full_name="other/other",
                         default_branch="other", clone_url="file:///tmp").items():
            with self.assertRaises(RuntimeError):
                gh.validate(user, dict(repo, **{k:v}))
        with self.assertRaises(RuntimeError):
            gh.validate(dict(user, id=1), repo)

    def test_wrong_owner(self):
        with patch.object(gh, "read", return_value=dict(id=5,login="other",created_at="2018-01-01")), \
                patch("heatmap.transact") as mutator:
            with self.assertRaises(RuntimeError):
                changeHeatmap(2020, "HELLO")
            mutator.assert_not_called()

    def test_private_excluded(self):
        c = dict(restrictedContributionsCount=0, totalRepositoryContributions=0,
                 repositoryContributions=dict(nodes=[]), contributionCalendar=dict(totalContributions=3))
        for k,v in gh.KINDS.items():
            c[k+"ContributionsByRepository"] = []
            c["total"+v+"Contributions"] = 0
        c["totalCommitContributions"] = 3
        for i,visibility in enumerate(("PUBLIC","PRIVATE"),1):
            row = dict(occurredAt="2020-02-29", commitCount=i)
            c["commitContributionsByRepository"].append(dict(
                repository=dict(databaseId=i, visibility=visibility),
                contributions=dict(nodes=[row], totalCount=i)))
        with patch.object(gh, "fetch", return_value=dict(databaseId=1, contributionsCollection=c)):
            counts,_ = gh.public_days(self.first, self.last, 1)
            self.assertEqual(counts, {date(2020,2,29):1})

    def test_round_trip(self):
        with TemporaryDirectory() as folder:
            def g(*args):
                return git(folder,"-c","user.name=test","-c","user.email=test@example.invalid",*args)
            g("init","--bare","--template=")
            tree = g("mktree")
            base = g("commit-tree",tree,"-m","original source")
            art = {2020: (self.p.text, Counter(self.p.additions))}
            tip = build(folder, base, art)
            self.assertEqual(inspect(folder, tip), (base, art))
            self.assertEqual(build(folder, base, art), tip)
            art[2021] = ("A", Counter({date(2021,2,5):3}))
            second = build(folder, base, art)
            self.assertEqual(inspect(folder, second), (base, art))
            art[2020] = ("B", Counter({date(2020,1,4):2}))
            self.assertEqual(inspect(folder, build(folder, base, art)), (base, art))
            self.assertEqual(build(folder,base,{}),base)
            for msg in ("unrelated code", PREFIX+'["2020-02-29", "A", 0]'):
                foreign = g("commit-tree",tree,"-p",tip,"-m",msg)
                with self.assertRaises(RuntimeError):
                    inspect(folder, foreign)

    def test_guard_blocks_push(self):
        with patch("heatmap.history.load", return_value=("tip","base",{})), \
             patch("heatmap.history.build",return_value="changed"), \
             patch.object(gh, "guard",side_effect=RuntimeError), \
             patch("heatmap.history.git") as g:
            with self.assertRaises(RuntimeError):
                transact(lambda p: None, True)
            g.assert_not_called()
