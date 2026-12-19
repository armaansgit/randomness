# Ranlogs

The website is generated from `everything.md` by `build.py`. The terminal reader
displays the same dated sections from the published HTML.

## Terminal reader

Install from this checkout with Python 3.10 or newer.

```bash
pipx install .
ranlogs
```

Without installing, preview the local page with

```bash
python3 -m ranlogs_cli --file index.html
```

After this code is pushed to the public repository, readers can install it with

```bash
pipx install git+https://github.com/armaansgit/randomness.git
ranlogs
```

The reader loads `https://ranlog.pages.dev/` when it starts. Use the arrow keys
or `j` and `k` to browse, Enter to read, Escape or the left arrow to return,
`r` to refresh the list, and `q` to quit. The most recent successful download
is cached for offline reading. Windows installations include `windows-curses`.

For scripts or plain output, use

```bash
ranlogs --list
ranlogs --read 9/12/26
ranlogs --file index.html --list
```

Use `--url URL` to read a different page with the same dated HTML structure.
Images are shown by their alternative text in the terminal.

## Publishing a post

Add the post and its date on a separate line at the end of `everything.md`,
then run `python3 build.py` and publish the updated Markdown and `index.html`
as usual. The terminal reader picks up the new dated section from the
published page on its next refresh or launch.
