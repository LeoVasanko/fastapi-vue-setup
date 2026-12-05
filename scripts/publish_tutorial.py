#!/usr/bin/env -S uv run
# ruff: noqa: B023, D103, EM102, PLW2901, RUF059, S310, T201, TRY003
"""Upload tutorial assets and publish rewritten copies of the articles."""

import argparse
import json
import mimetypes
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

from tutorial_codebases import build_codebases

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = ROOT / "docs" / "tutorial"
BASE_URL = "https://vasanko.com"
ARTICLES = {
    "FullStackTutorial.md": "coders/fullstack",
    "01-setup.md": "coders/fullstack/setup",
    "02-vue.md": "coders/fullstack/vue",
    "03-fastapi.md": "coders/fullstack/fastapi",
    "04-kanta.md": "coders/fullstack/kanta",
    "05-deploy.md": "coders/fullstack/deploy",
}
MARKDOWN_LINK = re.compile(r"(!?\[[^]]*\]\()([^\s)]+)([^)]*\))")
HTML_URL = re.compile(r"(\s(?:src|srcset)=)([\"'])([^\"']+)\2")


def test_suite() -> Path:
    output = TUTORIAL / "poll-box-tests.zip"
    frontend = TUTORIAL / "poll-box" / "frontend"
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        files = [
            frontend / "playwright.config.ts",
            *sorted((frontend / "e2e").glob("*.ts")),
            *sorted((frontend / "e2e").glob("*.py")),
            frontend / "e2e" / "server.mjs",
        ]
        for file in files:
            archive.write(file, str(Path("frontend") / file.relative_to(frontend)))
    return output


def is_local(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    return not parsed.scheme and not parsed.netloc and not url.startswith(("#", "/"))


def prepare() -> tuple[dict[str, str], dict[str, bytes | Path], dict[str, str]]:
    build_codebases()
    test_suite()
    replacements: dict[str, str] = {}
    resources: dict[str, bytes | Path] = {}
    rendered: dict[str, str] = {}

    for filename, article_path in ARTICLES.items():
        source = TUTORIAL / filename

        def markdown_url(match: re.Match) -> str:
            prefix, url, suffix = match.groups()
            if not is_local(url):
                return match.group(0)
            target = (source.parent / url).resolve()
            if target.name in ARTICLES and target.parent == TUTORIAL:
                new_url = "/" + ARTICLES[target.name]
            else:
                if not target.is_file():
                    raise FileNotFoundError(f"{source}: referenced file does not exist: {url}")
                replacements[url] = url
                resources[url] = target
                return match.group(0)
            replacements[url] = new_url
            return prefix + new_url + suffix

        def html_url(match: re.Match) -> str:
            prefix, quote, url = match.groups()
            if not is_local(url):
                return match.group(0)
            target = (source.parent / url).resolve()
            if not target.is_file():
                raise FileNotFoundError(f"{source}: referenced file does not exist: {url}")
            replacements[url] = url
            resources[url] = target
            return match.group(0)

        text = source.read_text()
        text = MARKDOWN_LINK.sub(markdown_url, text)
        text = HTML_URL.sub(html_url, text)
        article_paths = list(ARTICLES.values())
        index = article_paths.index(article_path)
        if next_path := article_paths[index + 1 : index + 2]:
            text = f"{text.rstrip()}\n\n{{cards: {next_path[0]}}}\n"
        rendered[filename] = text

    return replacements, resources, rendered


def upload(name: str, resource: bytes | Path, cookie: str) -> str:
    body = resource if isinstance(resource, bytes) else resource.read_bytes()
    content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    request = urllib.request.Request(
        f"{BASE_URL}/_api/files/{urllib.parse.quote(name)}",
        data=body,
        method="PUT",
        headers={"Cookie": cookie, "Content-Type": content_type},
    )
    with urllib.request.urlopen(request) as response:
        return json.load(response)["path"]


def save_article(path: str, markdown: str, cookie: str) -> None:
    title_match = re.match(r"#\s+(.+)", markdown)
    if title_match is None:
        raise ValueError(f"{path}: article has no title")
    request = urllib.request.Request(
        f"{BASE_URL}/_api/pages/{path}",
        data=json.dumps(
            {"title": title_match[1], "markdown": markdown, "published": True}
        ).encode(),
        method="PUT",
        headers={"Cookie": cookie, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        if response.status != 204:
            raise RuntimeError(f"{path}: unexpected response status {response.status}")


def rewrite_uploads(text: str, uploaded: dict[str, str]) -> str:
    for original, path in uploaded.items():
        text = text.replace(f"]({original})", f"]({path})")
        text = re.sub(
            rf"(\s(?:src|srcset)=)([\"']){re.escape(original)}\2",
            rf"\g<1>\g<2>{path}\g<2>",
            text,
        )
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="upload assets and articles")
    args = parser.parse_args()
    replacements, resources, rendered = prepare()

    if not args.publish:
        preview = {
            original: f"/_f/dry-run/{Path(original).name}" for original in resources
        }
        print(f"Prepared {len(resources)} resources and {len(rendered)} articles.")
        for filename, text in rendered.items():
            print(f"\n{filename} -> /{ARTICLES[filename]}")
            text = rewrite_uploads(text, preview)
            for line in text.splitlines():
                if (
                    "/_f/dry-run/" in line
                    or line.startswith("{cards: ")
                    or any(f"](/{path})" in line for path in ARTICLES.values())
                ):
                    print(line)
        print("\nDry run only; no requests were made. Use --publish to upload.")
        return

    cookie = os.environ.get("PASKIA_COOKIE")
    if not cookie:
        parser.error("PASKIA_COOKIE must contain the session cookie")
    if "=" not in cookie:
        cookie = f"__Host-paskia={cookie}"

    uploaded: dict[str, str] = {}
    for original, resource in resources.items():
        uploaded[original] = upload(Path(original).name, resource, cookie)
        print(f"Uploaded {original} -> {uploaded[original]}")

    for filename, article_path in ARTICLES.items():
        save_article(article_path, rewrite_uploads(rendered[filename], uploaded), cookie)
        print(f"Published /{article_path}")


if __name__ == "__main__":
    main()
