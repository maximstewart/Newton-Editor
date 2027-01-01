# Git Blame

Shows when each line was last changed, and by whom, left of the line numbers.

- `<Control><Shift>b` turns it on or off for the current file. It's off for all others, and
  after the file was closed.
- Hover over a line for its commit, and click it to copy the commit's id.
- Double click a line to open Git Specter at its commit, and at that line. Needs that plugin.
- Lines that aren't committed are empty. It's for the text in the editor, so it's right
  without saving too, half a second after the last change.
- New commits show up on saving, and on going back to the editor.
- It says so in the first line if the file isn't in git, isn't saved yet, or if git is missing.

Let go of B before Shift. The other way around it counts as `<Control>b`, which is for Telescope.
