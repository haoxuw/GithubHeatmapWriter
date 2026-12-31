# How to write HELLO WORLD on your GitHub contribution graph

A year looks like a tiny LED display. Each column is a week. Each row is a weekday. To draw the top of an H, choose two Sundays several weeks apart. To finish the uprights, fill the weekdays underneath them. The crossbar goes through Wednesday.

![The 2020 lettering plan](hello.svg)

## Start with the smallest useful experiment

Run `python -m heatmap demo 2020 "HELLO WORLD"` from the [project checkout](https://github.com/haoxuw/GithubHeatmapWriter). It works offline. The example takes 49 weeks and 133 lit squares. On a blank year that means one commit per square.

Now try `python -m heatmap preview 2020 "HELLO WORLD"` after signing in with GitHub CLI. A real calendar can have activity inside an O. The planner tries different widths and positions. It estimates how many additions will distinguish the strokes from the existing pattern, with a limit on total cost. It never subtracts contributions from another project.

## Why use a separate repository?

GitHub counts eligible commits by author date. The writer uses a public standalone repository and empty commits with a visible art label. A generated commit references the exact same tree as its parent. That makes the result inspectable. Compare the source and artwork tree IDs on GitHub or use Git locally.

For the [publishing steps](../README.md#publish-deliberately), choose a past year after your account was created. Verify the dates and check your profile after GitHub indexes the commits. If you try a busy year, share the preview and which letters are hard to read. That feedback helps improve the font.
