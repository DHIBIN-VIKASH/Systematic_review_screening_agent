import re
import json
import os

# Fields we surface to the screener. Any of these found in an entry is captured;
# everything else in the entry is ignored.
FIELDS = ['title', 'abstract', 'journal', 'year', 'author', 'doi']


def _strip_wrapper(value):
    """Strip surrounding whitespace, a trailing comma, and one layer of
    matching braces or double quotes from a raw BibTeX field value."""
    value = value.strip()
    if value.endswith(','):
        value = value[:-1].strip()
    if len(value) >= 2 and value[0] == '{' and value[-1] == '}':
        value = value[1:-1]
    elif len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        value = value[1:-1]
    return value.strip()


def _extract_field_value(text, start):
    """Read a field value beginning at index `start` (the char just after '=').

    Handles three BibTeX value forms:
      - {balanced braces}  (supports nested braces, e.g. "{{Giant Cell} Tumor}")
      - "quoted string"
      - bare value up to the next comma / newline (e.g. numeric years)

    Returns (raw_value, next_index).
    """
    i = start
    n = len(text)
    # Skip leading whitespace.
    while i < n and text[i] in ' \t\r\n':
        i += 1
    if i >= n:
        return '', i

    if text[i] == '{':
        depth = 0
        j = i
        while j < n:
            if text[j] == '{':
                depth += 1
            elif text[j] == '}':
                depth -= 1
                if depth == 0:
                    return text[i + 1:j], j + 1
            j += 1
        return text[i + 1:], n  # unbalanced; take the rest

    if text[i] == '"':
        j = i + 1
        while j < n:
            if text[j] == '"':
                return text[i + 1:j], j + 1
            j += 1
        return text[i + 1:], n  # unterminated; take the rest

    # Bare value: stop at comma or newline.
    j = i
    while j < n and text[j] not in ',\r\n':
        j += 1
    return text[i:j], j


def _parse_entry_body(body):
    """Parse the inside of a single @type{ ... } entry (the text between the
    outer braces) into a dict with a 'key' plus the recognised FIELDS."""
    comma = body.find(',')
    if comma == -1:
        key = body.strip()
        rest = ''
    else:
        key = body[:comma].strip()
        rest = body[comma + 1:]

    entry = {'key': key}
    for field in FIELDS:
        entry[field] = ''

    i = 0
    n = len(rest)
    while i < n:
        eq = rest.find('=', i)
        if eq == -1:
            break
        name = rest[i:eq].strip().strip(',').lower()
        raw, nxt = _extract_field_value(rest, eq + 1)
        value = _strip_wrapper(raw).replace('\n', ' ')
        value = re.sub(r'\s+', ' ', value).strip()

        if name in FIELDS:
            entry[name] = value

        i = nxt
        # Skip the trailing separator(s) before the next field name.
        while i < n and rest[i] in ', \t\r\n':
            i += 1

    return entry


def parse_bib(file_path):
    """Parse a BibTeX file into a list of entry dicts.

    Robust to whitespace around '=', quoted or braced values, nested braces,
    mixed-case/any entry types (@article, @Article, @inproceedings, ...), and
    spaces after the entry type ("@article {").
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    entries = []
    # Match any "@type{" entry start, case-insensitive, allowing spaces.
    for m in re.finditer(r'@(\w+)\s*\{', content):
        entry_type = m.group(1).lower()
        # These are not bibliographic records.
        if entry_type in ('comment', 'preamble', 'string'):
            continue

        # Walk from just after the opening brace to its balanced close.
        start = m.end()
        depth = 1
        i = start
        n = len(content)
        while i < n and depth > 0:
            c = content[i]
            if c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
            i += 1
        body = content[start:i - 1]  # text inside the outer braces
        entries.append(_parse_entry_body(body))

    return entries


if __name__ == "__main__":
    file_path = 'articles.bib'
    if not os.path.exists(file_path):
        print(f"Error: {file_path} not found.")
    else:
        data = parse_bib(file_path)
        with open('parsed_articles.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        print(f"Parsed {len(data)} articles saved to parsed_articles.json")
