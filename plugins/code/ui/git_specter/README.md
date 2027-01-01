# Git Specter

Shows the commits of the current file, and what each of them changed.

| Key | Does |
|---|---|
| `<Control><Shift>g` | Opens and closes it |
| Up, Down, Page Up, Page Down | Go through the commits |
| `<Control>Down`, `<Control>Up` | Next and previous change |
| `<Control>Left`, `<Control>Right` | Hide and show the list |
| Escape, or focusing something else | Closes it |

- **The list** starts with `Uncommitted`, if the text in the editor differs from the last
  commit. Then come the commits, from newest to oldest, also from before the file was renamed.
  Hover over one for its whole message.
- **The left view** is the file before the commit, and the right one after it. Lines without a
  number are only there so that both sides line up.
- **For more space**, drag the handles between the views and the list, or hide the list with its
  keys or the button at the top left. Keys still go through the commits while it's hidden. It
  all stays that way until Newton is closed.
- Text can be selected and copied, by mouse, or with Shift and the arrow keys. `<Control><Shift>`
  and the arrow keys select by word.
- Git Blame opens it at a line's commit with a double click. Other plugins can do so with the
  event `show_file_commit`.
- Merges are only listed if they changed the file themselves, such as for a conflict.
- Changes to only the line ends aren't shown.
- Files over 2 MB, and those that aren't text, aren't shown either.

Let go of G before Shift and Control.
