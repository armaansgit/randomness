"""Keyboard navigation and terminal rendering."""

import curses
import re
import unicodedata

from .reader import LoadError


def cell_width(text):
    return sum(
        0 if unicodedata.combining(c) or unicodedata.category(c) in ("Cf", "Me")
        else 2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
        for c in text
    )


def clip_cells(text, width):
    result = []
    used = 0
    for char in text:
        size = cell_width(char)
        if used + size > width:
            break
        result.append(char)
        used += size
    return "".join(result)


def wrap_text(text, width):
    """Wrap terminal lines by display width, including wide characters."""
    width = max(2, width)
    lines = []
    for paragraph in text.split("\n"):
        words = re.findall(r"\S+", paragraph)
        if not words:
            lines.append("")
            continue
        line = ""
        for word in words:
            candidate = f"{line} {word}" if line else word
            if cell_width(candidate) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
                line = ""
            while cell_width(word) > width:
                piece = clip_cells(word, width) or word[0]
                lines.append(piece)
                word = word[len(piece):]
            line = word
        if line:
            lines.append(line)
    return lines


def colors(screen):
    """Use the website blue when the terminal supports custom colors."""
    normal, selected = curses.A_NORMAL, curses.A_REVERSE | curses.A_BOLD
    if not curses.has_colors():
        return normal, selected
    try:
        curses.start_color()
        blue = curses.COLOR_BLUE
        if curses.can_change_color() and curses.COLORS > 16:
            curses.init_color(16, 227, 333, 702)
            blue = 16
        curses.init_pair(1, curses.COLOR_WHITE, blue)
        curses.init_pair(2, blue, curses.COLOR_WHITE)
        normal = curses.color_pair(1)
        selected = curses.color_pair(2) | curses.A_BOLD
        screen.bkgd(" ", normal)
    except curses.error:
        pass
    return normal, selected


def run(screen, posts, source, reload_posts):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    normal, highlight = colors(screen)
    selected = 0
    offset = 0
    reading = False
    scroll = 0
    message = source

    def put(y, x, value, attr=normal):
        height, width = screen.getmaxyx()
        if not (0 <= y < height and 0 <= x < width - 1):
            return
        value = clip_cells(value, width - x - 1)
        try:
            screen.addstr(y, x, value, attr)
        except curses.error:
            pass

    def centered(y, value, attr=normal):
        _, width = screen.getmaxyx()
        value = clip_cells(value, max(0, width - 2))
        put(y, max(0, (width - cell_width(value)) // 2), value, attr)

    while True:
        height, width = screen.getmaxyx()
        screen.erase()
        if height < 8 or width < 24:
            put(0, 0, "Terminal too small. Resize or press q.")
            screen.refresh()
            if screen.getch() in (ord("q"), ord("Q")):
                return
            continue

        centered(0, "R A N L O G S", highlight)
        centered(1, "Reading " + posts[selected].date if reading else "Terminal edition")
        put(2, 1, "-" * (width - 3))
        rows = height - 6
        if reading:
            text_width = min(76, width - 4)
            lines = wrap_text(posts[selected].body, text_width)
            scroll = max(0, min(scroll, max(0, len(lines) - rows)))
            left = max(1, (width - text_width) // 2)
            for row, line in enumerate(lines[scroll:scroll + rows], start=4):
                put(row, left, line)
            hint = "Up/Down scroll   Esc back   q quit"
            status = f"{scroll + 1}/{max(1, len(lines))}  |  {message}"
        else:
            selected = max(0, min(selected, len(posts) - 1))
            if selected < offset:
                offset = selected
            if selected >= offset + rows:
                offset = selected - rows + 1
            offset = max(0, min(offset, max(0, len(posts) - rows)))
            for row, post in enumerate(posts[offset:offset + rows], start=4):
                index = offset + row - 4
                marker = "> " if index == selected else "  "
                centered(row, f"{marker}{post.date}  {post.title}", highlight if index == selected else normal)
            hint = "Up/Down browse   Enter read   r refresh   q quit"
            status = f"{selected + 1}/{len(posts)}  |  {message}"
        centered(height - 2, status)
        centered(height - 1, hint)
        screen.refresh()

        key = screen.getch()
        if key in (ord("q"), ord("Q")):
            return
        if reading:
            if key in (27, curses.KEY_LEFT, curses.KEY_BACKSPACE, 8, 127):
                reading = False
            elif key in (curses.KEY_DOWN, ord("j")):
                scroll += 1
            elif key in (curses.KEY_UP, ord("k")):
                scroll -= 1
            elif key == curses.KEY_NPAGE:
                scroll += rows
            elif key == curses.KEY_PPAGE:
                scroll -= rows
            elif key == curses.KEY_HOME:
                scroll = 0
            elif key == curses.KEY_END:
                scroll = len(lines)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected += 1
        elif key in (curses.KEY_UP, ord("k")):
            selected -= 1
        elif key == curses.KEY_NPAGE:
            selected += rows
        elif key == curses.KEY_PPAGE:
            selected -= rows
        elif key == curses.KEY_HOME:
            selected = 0
        elif key == curses.KEY_END:
            selected = len(posts) - 1
        elif key in (10, 13, curses.KEY_ENTER, curses.KEY_RIGHT):
            reading = True
            scroll = 0
        elif key in (ord("r"), ord("R")):
            centered(height - 2, "Loading...")
            screen.refresh()
            try:
                date = posts[selected].date
                posts, message = reload_posts()
                selected = next((i for i, post in enumerate(posts) if post.date == date), 0)
                offset = 0
            except LoadError:
                message = "Refresh failed; showing previous logs"
        # Clamp before the next key can open a post.
        selected = max(0, min(selected, len(posts) - 1))
