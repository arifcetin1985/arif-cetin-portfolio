"""Submit changed public pages only after their production versions are live."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

HOST = 'www.arifcetin.com'
BASE = 'https://' + HOST + '/'
KEY_FILE = 'b7a4f07421800850e38c61c9e8367a23.txt'
ENDPOINT = 'https://api.indexnow.org/indexnow'


def git(*args):
    return subprocess.check_output(['git', *args])


def sitemap(data):
    return {node.text for node in ET.fromstring(data).findall('{*}url/{*}loc')}


def changes(before):
    if not re.fullmatch('[a-f0-9]{40}', before):
        raise ValueError('Expected a full commit SHA')
    paths = git('diff', '--name-only', '--no-renames', '-z', before, 'HEAD').decode().split(chr(0))
    current = sitemap(Path('sitemap.xml').read_bytes())
    previous = sitemap(git('show', before + ':sitemap.xml'))
    # One-time announcement of the recently launched archive.
    urls = current.copy() if KEY_FILE in paths else current - previous
    for path in paths:
        if not path.endswith('.html'):
            continue
        url = BASE + ('' if path == 'index.html' else path)
        if url in current or (url in previous and not Path(path).exists()):
            urls.add(url)
    pages = {}
    for url in sorted(urls):
        if not url.startswith(BASE):
            raise ValueError('Unexpected sitemap host')
        path = url[len(BASE):] or 'index.html'
        if not re.fullmatch(r'(?:[\w-]+/)*[\w-]+\.html', path):
            raise ValueError('Unexpected sitemap path')
        pages[url] = Path(path).read_bytes() if url in current else None
    return pages


def live(item):
    url, expected = item
    try:
        req = urllib.request.Request(url, headers={'Cache-Control': 'no-cache'})
        with urllib.request.urlopen(req, timeout=12) as resp:
            return resp.status == 200 and resp.read() == expected
    except urllib.error.HTTPError as err:
        return expected is None and err.code in (404, 410)
    except OSError:
        return False


def main():
    pages = changes(os.environ['BEFORE'])
    if not pages:
        print('No changed public pages.')
        return
    key = Path(KEY_FILE).read_text().strip()
    key_url = BASE + KEY_FILE
    pending = {key_url: key.encode(), **pages}
    deadline = time.monotonic() + 480
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        while pending:
            results = list(pool.map(live, pending.items()))
            pending = {u: pending[u] for u, ok in zip(pending, results) if not ok}
            if pending:
                if time.monotonic() > deadline:
                    raise RuntimeError('Publication unconfirmed: ' + ', '.join(pending))
                time.sleep(12)
    payload = dict(host=HOST, key=key, keyLocation=key_url, urlList=list(pages))
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json; charset=utf-8'})
    with urllib.request.urlopen(req, timeout=35) as resp:
        if resp.status not in (200, 202):
            raise RuntimeError('Unexpected HTTP status: ' + str(resp.status))
        result = f'IndexNow HTTP {resp.status} — {len(pages)} URLs'
        print(result)
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
                print(result, *pages, sep='\n\n', file=summary)


if __name__ == '__main__':
    main()
