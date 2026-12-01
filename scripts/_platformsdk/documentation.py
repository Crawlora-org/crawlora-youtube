"""Emit public documentation, examples, and registry workflows for platform clients."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

from .utm import start_links
from typing import Any


_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}


def _vendor_directory(assets: Path) -> Path:
    candidates = (
        assets / "vendor",
        assets,
        Path(__file__).parent / "vendor",
    )
    return next(
        (candidate for candidate in candidates if (candidate / "typescript_generator.py").is_file()),
        candidates[-1],
    )


def _canonical_method_names(spec: dict[str, Any], assets: Path) -> dict[str, dict[str, str]]:
    """Read method aliases from the pinned TypeScript and Python generators."""
    vendor = _vendor_directory(assets)
    original_path = str(vendor)
    sys.path.insert(0, original_path)
    try:
        loaded: dict[str, Any] = {}
        for label, filename in (
            ("javascript", "typescript_generator.py"),
            ("python", "python_generator.py"),
            ("rust", "rust/generate.py"),
        ):
            module_name = f"_platformsdk_docs_{label}_generator"
            module_spec = importlib.util.spec_from_file_location(module_name, vendor / filename)
            if module_spec is None or module_spec.loader is None:
                raise RuntimeError(f"unable to load pinned {label} generator from {vendor}")
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            loaded[label] = module
    finally:
        if sys.path and sys.path[0] == original_path:
            sys.path.pop(0)

    result: dict[str, dict[str, str]] = {}
    for language, generator in loaded.items():
        model = generator.core.build_model(spec, generator.POLICY)
        if language == "rust":
            result[language] = {
                operation_id: f"{group}.{method_name}"
                for group, methods in model.groups.items()
                for method_name, operation_id in methods.items()
            }
        else:
            result[language] = {
                operation_id: method_name
                for methods in model.groups.values()
                for method_name, operation_id in methods.items()
            }
    return result


def _operations(spec: dict[str, Any], platform: str, method_names: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    operations: list[dict[str, Any]] = []
    for path, path_item in (spec.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for verb, operation in path_item.items():
            if verb.lower() not in _METHODS or not isinstance(operation, dict):
                continue
            operation_id = str(operation.get("operationId") or "")
            tags = [str(tag).strip().lower() for tag in operation.get("tags", [])]
            if tags and platform.lower() not in tags and not operation_id.lower().startswith(platform.lower() + "-"):
                continue
            try:
                js_name = method_names["javascript"][operation_id]
                py_name = method_names["python"][operation_id]
            except KeyError as error:
                raise ValueError(f"operation {operation_id!r} is missing from the pinned client models") from error
            params = [
                p
                for p in operation.get("parameters", [])
                if isinstance(p, dict) and p.get("in") in {"path", "query", "body", "formData"}
            ]
            operations.append(
                {
                    "id": operation_id,
                    "js": js_name,
                    "py": py_name,
                    "rust": method_names["rust"][operation_id],
                    "verb": verb.upper(),
                    "path": str(path),
                    "summary": str(operation.get("summary") or operation.get("description") or operation_id).split("\n", 1)[0],
                    "params": params,
                    "produces": [str(x).lower() for x in operation.get("produces", [])],
                }
            )
    operations.sort(key=lambda op: (op["js"].casefold(), op["path"]))
    return operations


def _param_label(param: dict[str, Any]) -> str:
    name = str(param.get("name", "value"))
    required = "required" if param.get("required") else "optional"
    location = str(param.get("in", "parameter"))
    allowed = param.get("enum") or (param.get("items") or {}).get("enum") or []
    encoded_values = ["`" + str(value).replace("|", "\\|") + "`" for value in allowed]
    suffix = f"; values: {', '.join(encoded_values)}" if encoded_values else ""
    return f"`{name}` ({location}, {required}{suffix})"


def _operation_catalog(operations: list[dict[str, Any]]) -> str:
    rows = ["| JavaScript | Python | Rust | Endpoint | Parameters | Description |", "| --- | --- | --- | --- | --- | --- |"]
    for op in operations:
        params = ", ".join(_param_label(param) for param in op["params"]) or "—"
        summary = op["summary"].replace("|", "\\|").replace("\n", " ")
        rows.append(f"| `{op['js']}` | `{op['py']}` | `{op['rust']}` | `{op['verb']} {op['path']}` | {params} | {summary} |")
    return "\n".join(rows)


def public_api_summary(config: dict[str, Any]) -> str:
    """Return the curated endpoint-area phrase used by package landing pages."""
    if coverage := config.get("coverage_summary"):
        return str(coverage)
    # Previously generated package configurations only carried Java prose.
    description = str(config.get("java_description") or "")
    marker = " API, with "
    if marker in description:
        summary = description.split(marker, 1)[1]
        summary = summary.split(". Requires a Crawlora API key.", 1)[0]
        # Older descriptions read "with [direct] methods for <areas>"; keep only
        # the areas so sentences built around the summary stay grammatical.
        summary = re.sub(r"^(?:direct )?methods for ", "", summary.strip())
        if summary.strip():
            return summary.strip().rstrip(".")
    display = str(config.get("display_name") or config.get("platform") or "platform")
    return f"the supported {display} API endpoints"


def seo_keywords(config: dict[str, Any]) -> list[str]:
    """Build registry search keywords from the platform name and curated coverage.

    Registry search matches keywords literally, so every coverage area is
    qualified with the platform ("tiktok-comments", not "comments") and the
    platform also gets the "-api", "-scraper" and "-data" forms people type.
    """
    platform = str(config.get("platform") or "platform").lower()
    display = str(config.get("display_name") or platform).lower()
    display_keyword = re.sub(r"[^a-z0-9]+", "-", display).strip("-")
    names = [platform]
    if display_keyword and display_keyword != platform:
        names.append(display_keyword)

    keywords = ["crawlora", "api-client", "sdk", "web-scraping", "scraping-api", *names]
    for suffix in ("api", "scraper", "data"):
        keywords.extend(f"{name}-{suffix}" for name in names)

    ignored = {
        "and", "for", "from", "the", "with", "of", "to", "by", "a", "an", "api", "direct", "methods", "method",
    }
    summary = public_api_summary(config)
    for area in re.split(r"[,;]|\bplus\b", summary.lower()):
        words = [word for word in re.findall(r"[a-z0-9]+", area) if word not in ignored]
        if not words or len(words) > 3:
            continue
        if platform not in words:
            words.insert(0, platform)
        keyword = "-".join(words)
        if keyword not in keywords:
            keywords.append(keyword)
    return list(dict.fromkeys(keywords))[:20]


def _endpoint_table(operations: list[dict[str, Any]]) -> str:
    rows = ["| Method | Endpoint | API operation | Description |", "| --- | --- | --- | --- |"]
    for operation in sorted(operations, key=lambda op: (str(op["path"]).casefold(), str(op["verb"]))):
        summary = str(operation.get("summary") or operation.get("id") or "").split("\n", 1)[0]
        summary = summary.replace("|", "\\|").replace("`", "\\`").replace("\r", " ")
        rows.append(
            f"| `{operation['verb']}` | `{operation['path']}` | `{operation['id']}` | {summary} |"
        )
    return "\n".join(rows)


def endpoint_table_from_spec(spec: dict[str, Any], platform: str) -> str:
    """Render the complete, parameter-free endpoint list for package READMEs."""
    operations: list[dict[str, str]] = []
    for path, path_item in (spec.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for verb, operation in path_item.items():
            if verb.lower() not in _METHODS or not isinstance(operation, dict):
                continue
            operation_id = str(operation.get("operationId") or "")
            tags = [str(tag).strip().lower() for tag in operation.get("tags", [])]
            belongs = platform.lower() in tags or operation_id.lower().startswith(platform.lower() + "-")
            if not operation_id or not belongs:
                continue
            operations.append({
                "verb": verb.upper(),
                "path": str(path),
                "id": operation_id,
                "summary": str(operation.get("summary") or operation.get("description") or operation_id),
            })
    return _endpoint_table(operations)


def _example_values(platform: str, operations: list[dict[str, Any]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Choose useful calls using only methods and parameter names in this spec."""
    by_id = {op["id"].lower(): op for op in operations}
    selected: list[tuple[dict[str, Any], dict[str, Any]]] = []

    def add(operation_id: str, values: dict[str, Any]) -> None:
        op = by_id.get(operation_id.lower())
        if op is None:
            return
        known = {str(p.get("name")) for p in op["params"]}
        selected.append((op, {k: v for k, v in values.items() if k in known}))

    if platform == "sofascore":
        add("sofascore-search", {"q": "Liverpool"})
        add("sofascore-live-events", {"sport": "football"})
    elif platform == "flashscore":
        add("flashscore-sports", {})
        add("flashscore-scores", {"sport": "football", "day_offset": 0})
    elif platform == "fotmob":
        add("fotmob-leagues", {})
        add("fotmob-search", {"term": "Premier League"})
    elif platform == "youtube":
        add("youtube-search", {"q": "science explainers", "type": "video"})
        add("youtube-video", {"id": "dQw4w9WgXcQ"})
        add("youtube-transcript", {"id": "dQw4w9WgXcQ", "format": "text"})
    elif platform == "bbb":
        add("bbb-search", {"query": "coffee", "location": "New York, NY"})
        add("bbb-business", {"url": "https://www.bbb.org/us/tx/austin/profile/plumber/calixto-plumbing-0825-1000223803"})
        add("bbb-scamtracker-search", {"query": "package delivery", "state": "NY"})
    elif platform == "reddit":
        add("reddit-search", {"q": "open source"})
        add("reddit-subreddit-posts", {"subreddit": "technology"})
    elif platform == "tiktok":
        add("tiktok-search", {"keyword": "science"})
        add("tiktok-trending", {})
    elif platform == "tiktok-mobile":
        add("tiktok-mobile-feed", {})
        add("tiktok-mobile-search-sug", {"keyword": "science"})
    elif platform == "xiaohongshu":
        add("xiaohongshu-explore", {})
        add("xiaohongshu-search-suggest", {"keyword": "coffee"})
    elif platform == "rednote":
        add("rednote-explore", {})
        add("rednote-search-suggest", {"keyword": "coffee"})
    elif platform == "kick":
        add("kick-categories", {})
        add("kick-livestreams", {})
    elif platform == "wattpad":
        add("wattpad-search", {"query": "romance"})
        add("wattpad-categories", {})
    elif platform == "reelshort":
        add("reelshort-home", {})
        add("reelshort-search", {"keywords": "romance"})
    elif platform == "dramabox":
        add("dramabox-home", {})
        add("dramabox-search", {"keyword": "romance"})
    elif platform == "wallapop":
        add("wallapop-filters", {"q": "bicycle"})
        add("wallapop-categories", {})
    elif platform == "jumia":
        add("jumia-countries", {})
        add("jumia-search", {"country": "ng", "q": "phone"})
    elif platform == "cardmarket":
        add("cardmarket-games", {})
        add("cardmarket-catalog", {"q": "blue eyes"})
    elif platform == "fanduel":
        add("fanduel-casino-categories", {})
        add("fanduel-racing-tracks", {})
    elif platform == "fussballde":
        add("fussballde-club-search", {"text": "Bayern"})
        add("fussballde-national-top-scorers", {})
    elif platform == "opendota":
        add("opendota-heroes", {})
        add("opendota-pro-matches", {})
    elif platform == "cricbuzz":
        add("cricbuzz-matches", {})
        add("cricbuzz-schedule", {})
    elif platform == "gosugamers":
        add("gosugamers-games", {})
        add("gosugamers-matches", {})
    elif platform == "lolesports":
        add("lolesports-schedule", {"hl": "en-US"})
        add("lolesports-leagues", {})
    elif platform == "vlr":
        add("vlr-matches", {})
        add("vlr-events", {})
    elif platform == "bo3":
        add("bo3-match-history", {})
        add("bo3-economy-baseline", {})
    elif platform == "modrinth":
        add("modrinth-search", {"query": "sodium", "limit": 5})
        add("modrinth-statistics", {})
    elif platform == "openligadb":
        add("openligadb-leagues", {"season": 2026})
        add("openligadb-sports", {})
        add("openligadb-result-types", {})
    elif platform == "speedrun":
        add("speedrun-games", {"name": "Super Mario 64", "max": 5})
        add("speedrun-resource-options", {})
    elif platform == "fortnite":
        add("fortnite-genres", {})
        add("fortnite-islands", {"size": 5})
    elif platform == "lichess":
        add("lichess-enums", {})
        add("lichess-puzzle-daily", {})
    elif platform == "liquipedia":
        add("liquipedia-wikis", {})
        add("liquipedia-search", {"wiki": "counterstrike", "q": "Major", "srlimit": "5"})
    elif platform == "chesscom":
        add("chesscom-puzzle", {})
        add("chesscom-puzzle-random", {})
    elif platform == "nba":
        add("nba-games", {})
        add("nba-enums", {})
    elif platform == "faceit":
        add("faceit-games", {})
        add("faceit-banlist-stats", {})
    elif platform == "mlb":
        add("mlb-discovery", {})
        add("mlb-editorial-feed", {"slug": "mlb"})
    elif platform == "yahoo-sports":
        add("yahoo-sports-dropdown-catalog", {})
        add("yahoo-sports-game", {"league": "nfl"})
    elif platform == "yahoo-finance":
        add("yahoo-finance-calendars", {})
        add("yahoo-finance-industries", {})
    elif platform == "draftkings":
        add("draftkings-casino-directory", {})
        add("draftkings-casino-slots-guide", {})
    elif platform == "rottentomatoes":
        add("rottentomatoes-browse-filters", {})
        add("rottentomatoes-browse-movies", {"list": "movies_in_theaters"})
    elif platform == "x":
        add("x-trending", {})
        add("x-post", {"id": "1234567890"})
    elif platform == "instagram":
        add("instagram-profile", {"username": "instagram"})
        add("instagram-post", {"id": "0", "post_id": "C0ffee12345"})
    elif platform == "linkedin":
        add("linkedin-product-categories", {})
        add("linkedin-company", {"id": "microsoft"})
    elif platform == "luma":
        add("luma-categories", {})
        add("luma-places", {"latitude": 40.7128, "longitude": -74.0060})
    elif platform == "booksy":
        add("booksy-categories", {"country": "us"})
        add("booksy-businesses", {"query": "barber", "country": "us", "page_size": 10})
    elif platform == "fever":
        add("fever-top-cities", {})
        add("fever-cities", {"query": "New York"})
    elif platform == "boardgamegeek":
        add("boardgamegeek-taxonomy", {})
        add("boardgamegeek-game", {"id": "13"})
    elif platform == "klook":
        add("klook-categories", {})
        add("klook-search", {"query": "museum", "city_id": 28})
    elif platform == "amazon":
        add("amazon-search", {"k": "wireless headphones"})
        add("amazon-suggest", {"keyword": "wireless headphones"})
    elif platform == "imdb":
        add("imdb-search", {"query": "Inception"})
        add("imdb-charts", {})
    elif platform == "google":
        add("google-news", {"q": "artificial intelligence"})
        add("google-map-search", {"mapSearchOption": {"keyword": "coffee shops in Seattle", "country": "us", "language": "en"}})
        add("google-trends-trending", {"geo": "US"})
    elif platform == "bing":
        add("bing-search", {"q": "open source web crawler"})
        add("bing-news", {"q": "technology"})
    elif platform == "brave":
        add("brave-search", {"q": "open source web crawler"})
        add("brave-suggest", {"q": "open source"})
    elif platform == "duckduckgo":
        add("duckduckgo-search", {"q": "open source web crawler"})
        add("duckduckgo-news", {"q": "technology"})
    elif platform == "ebay":
        add("ebay-seller", {"seller": "musicmagpie"})
        add("ebay-search", {"option": {"keyword": "vintage camera"}})
    elif platform == "googleplay":
        add("googleplay-search", {"term": "podcast player"})
        add("googleplay-app", {"app_id": "com.spotify.music"})
    elif platform == "appstore":
        add("appstore-search", {"term": "podcast player"})
        add("appstore-app", {"id": "324684580"})
    elif platform == "airbnb":
        add("airbnb-search", {"location": "Lisbon, Portugal"})
        add("airbnb-room", {"id": "7743405"})
    elif platform == "spotify":
        add("spotify-search", {"q": "daft punk"})
        add("spotify-track", {"id": "4cOdK2wGLETKBW3PvgPWqT"})
    return selected


def _render_examples(platform: str, config: dict[str, Any], operations: list[dict[str, Any]]) -> tuple[str, str]:
    calls = _example_values(platform, operations)
    cls = str(config["class_name"])
    module = str(config["module_name"])
    js_lines = [
        f"import {{ {cls} }} from \"../javascript/src/index.js\";",
        "",
        "const apiKey = process.env.CRAWLORA_API_KEY;",
        "if (!apiKey) throw new Error(\"Set CRAWLORA_API_KEY before running this example.\");",
        f"const client = new {cls}({{ apiKey }});",
        "",
    ]
    py_lines = [
        "import os",
        "",
        f"from {module} import {cls}",
        "",
        "api_key = os.environ.get(\"CRAWLORA_API_KEY\")",
        "if not api_key:",
        '    raise RuntimeError("Set CRAWLORA_API_KEY before running this example.")',
        "",
        f"with {cls}(api_key=api_key) as client:",
    ]
    if not calls:
        raise ValueError(f"no contract-backed example calls are configured for {platform}")
    for op, values in calls:
        js_args = ", ".join(f"{key}: {json.dumps(value)}" for key, value in values.items())
        py_args = ", ".join(f"{key}={value!r}" for key, value in values.items())
        js_lines.extend([f"  const {op['js']} = await client.{op['js']}({{ {js_args} }});", f"  console.log({json.dumps(op['js'])}, {op['js']});"])
        py_lines.extend([f"    {op['py']} = client.{op['py']}({py_args})", f"    print({op['py']!r}, {op['py']})"])
    js_lines.append("")
    py_lines.append("")
    return "\n".join(js_lines), "\n".join(py_lines)


def _render_readme_calls(
    calls: list[tuple[dict[str, Any], dict[str, Any]]],
    language: str,
    *,
    indent: str,
    asynchronous: bool = False,
) -> str:
    """Render concise package-install examples from contract-selected calls."""
    lines: list[str] = []
    for index, (operation, values) in enumerate(calls, start=1):
        method = operation["js"] if language == "javascript" else operation["py"]
        if language == "javascript":
            args = ", ".join(f"{key}: {json.dumps(value)}" for key, value in values.items())
            argument_object = "{ " + args + " }" if args else "{}"
            await_prefix = "await " if asynchronous else ""
            lines.extend(
                [
                    f"{indent}const result{index} = {await_prefix}client.{method}({argument_object});",
                    f"{indent}console.log(result{index});",
                ]
            )
        else:
            args = ", ".join(f"{key}={value!r}" for key, value in values.items())
            await_prefix = "await " if asynchronous else ""
            lines.extend(
                [
                    f"{indent}result_{index} = {await_prefix}client.{method}({args})",
                    f"{indent}print(result_{index})",
                ]
            )
    return "\n".join(lines)


def _php_value(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(value, list):
        return "[" + ", ".join(_php_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "[" + ", ".join(f"{_php_value(str(key))} => {_php_value(item)}" for key, item in value.items()) + "]"
    return str(value)


def _npm_oidc_validation_values(platform: str) -> tuple[str, str]:
    """Keep BBB's existing opt-in npm OIDC staging check without affecting other packages."""
    if platform != "bbb":
        return "", ""
    dispatch_input = """    inputs:
      validate_npm_trusted_publishing:
        description: Stage a non-public prerelease to verify npm OIDC publishing.
        required: false
        default: false
        type: boolean"""
    validation_job = """  validate-npm-trusted-publisher:
    if: ${{ github.event_name == 'workflow_dispatch' && inputs.validate_npm_trusted_publishing }}
    needs: [validate, verify-release-version]
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 24
          registry-url: https://registry.npmjs.org
          scope: '@crawlora-org'
      - name: Install npm trusted-publishing-capable CLI
        run: |
          npm install --global npm@11.21.0
          test "$(npm --version)" = "11.21.0"
      - name: Stage a non-public OIDC validation version
        working-directory: javascript
        env:
          BASE_VERSION: ${{ needs.verify-release-version.outputs.version }}
          RUN_NUMBER: ${{ github.run_number }}
        run: |
          npm version "${BASE_VERSION}-oidc-validation.${RUN_NUMBER}" --no-git-tag-version --ignore-scripts
          npm stage publish --access public --tag oidc-validation

"""
    return dispatch_input, validation_job


def _values(config: dict[str, Any], operations: list[dict[str, Any]]) -> dict[str, str]:
    platform = str(config["platform"])
    display = str(config["display_name"])
    cls = str(config["class_name"])
    async_cls = str(config["async_class_name"])
    npm = str(config["npm_name"])
    py_name = str(config["python_name"])
    module = str(config["module_name"])
    go_module = str(config.get("golang_module_name", f"github.com/Crawlora-org/crawlora-{platform}"))
    gem_name = str(config.get("ruby_gem_name", f"crawlora-{platform}"))
    composer_name = str(config.get("php_package_name", f"crawlora/{platform}"))
    maven_group = str(config.get("maven_group_id", "net.crawlora"))
    maven_artifact = str(config.get("maven_artifact_id", f"crawlora-{platform}"))
    repo = str(config["repository"])
    version = str(config["version"])
    js_example, py_example = _render_examples(platform, config, operations)
    calls = _example_values(platform, operations)
    php_operation, php_params = calls[0]
    php_namespace = str(config.get("php_namespace") or platform.capitalize())
    php_class = chr(92).join(("", "Crawlora", php_namespace, "Client"))
    php_example = "\n".join([
        "<?php",
        "require __DIR__ . '/vendor/autoload.php';",
        "",
        "$apiKey = getenv('CRAWLORA_API_KEY');",
        "if (!$apiKey) throw new RuntimeException('Set CRAWLORA_API_KEY before running this example.');",
        f"$client = new {php_class}(apiKey: $apiKey);",
        f"$result = $client->request({json.dumps(php_operation['id'])}, {_php_value(php_params)});",
        "print_r($result);",
        "$client->close();",
    ])
    async_calls = calls[:1]
    if platform == "youtube":
        async_calls = [next((call for call in calls if call[0]["id"].lower() == "youtube-transcript"), calls[0])]
    transcript_formats = []
    transcript_op = next((op for op in operations if op["id"].lower() == "youtube-transcript"), None)
    if transcript_op:
        fmt_param = next((p for p in transcript_op["params"] if p.get("name") == "format"), {})
        transcript_formats = fmt_param.get("enum") or (fmt_param.get("items") or {}).get("enum") or []
    if platform == "flashscore":
        special_notes = "The Flashscore scores feed preserves its upstream delimited text response."
    elif platform == "youtube":
        formats = ", ".join(f"`{item}`" for item in transcript_formats)
        special_notes = (
            f"YouTube clients include all {len(operations)} operations from the contract; transcript calls can request "
            f"plain text with `format=\"text\"` (Python) or `format: \"text\"` (JavaScript). "
            f"The contract lists these transcript formats: {formats}."
        )
    else:
        special_notes = ""
    sync_schedules = {
        "sofascore": "17 3 * * *",
        "flashscore": "27 3 * * *",
        "fotmob": "37 3 * * *",
        "youtube": "47 3 * * *",
        "bbb": "57 3 * * *",
        "reddit": "07 4 * * *",
        "tiktok": "17 4 * * *",
        "amazon": "27 4 * * *",
        "imdb": "37 4 * * *",
        "google": "47 4 * * *",
        "bing": "57 4 * * *",
        "brave": "07 5 * * *",
        "duckduckgo": "17 5 * * *",
        "ebay": "27 5 * * *",
        "googleplay": "37 5 * * *",
        "appstore": "47 5 * * *",
        "airbnb": "57 5 * * *",
        "spotify": "07 6 * * *",
        "tiktok-mobile": "17 6 * * *",
        "xiaohongshu": "22 6 * * *",
        "rednote": "27 6 * * *",
        "kick": "32 6 * * *",
        "wattpad": "37 6 * * *",
        "reelshort": "42 6 * * *",
        "dramabox": "47 6 * * *",
        "wallapop": "52 6 * * *",
        "jumia": "57 6 * * *",
        "cardmarket": "02 7 * * *",
        "fanduel": "07 7 * * *",
        "fussballde": "12 7 * * *",
        "opendota": "17 7 * * *",
        "cricbuzz": "22 7 * * *",
        "gosugamers": "27 7 * * *",
        "lolesports": "32 7 * * *",
        "vlr": "37 7 * * *",
        "bo3": "42 7 * * *",
        "modrinth": "47 7 * * *",
        "openligadb": "52 7 * * *",
        "speedrun": "57 7 * * *",
        "fortnite": "02 8 * * *",
        "lichess": "07 8 * * *",
        "liquipedia": "12 8 * * *",
        "chesscom": "17 8 * * *",
        "nba": "22 8 * * *",
        "faceit": "27 8 * * *",
        "mlb": "32 8 * * *",
        "yahoo-sports": "37 8 * * *",
        "yahoo-finance": "42 8 * * *",
        "draftkings": "47 8 * * *",
        "rottentomatoes": "52 8 * * *",
        "x": "57 8 * * *",
        "instagram": "02 9 * * *",
        "linkedin": "07 9 * * *",
        "luma": "12 9 * * *",
        "booksy": "17 9 * * *",
        "fever": "22 9 * * *",
        "boardgamegeek": "27 9 * * *",
        "klook": "32 9 * * *",
    }
    try:
        sync_cron = sync_schedules[platform]
    except KeyError as error:
        raise ValueError(f"no daily contract sync schedule is configured for {platform}") from error
    catalog = _operation_catalog(operations)
    oidc_dispatch_input, oidc_validation_job = _npm_oidc_validation_values(platform)
    return {
        "PLATFORM": platform,
        "CONTEXT7_LIBRARY": f"/crawlora-org/crawlora-{platform}",
        "DISPLAY_NAME": display,
        "API_PATH_PREFIX": str(config.get("api_path_prefix", "/" + platform + "/")),
        "CLASS_NAME": cls,
        "ASYNC_CLASS_NAME": async_cls,
        "NPM_NAME": npm,
        "PYTHON_NAME": py_name,
        "MODULE_NAME": module,
        "GO_MODULE": go_module,
        "GEM_NAME": gem_name,
        "COMPOSER_NAME": composer_name,
        "RUST_CRATE_NAME": str(config.get("rust_crate_name", f"crawlora-{platform}")),
        "RUST_MODULE_NAME": str(config.get("rust_module_name", f"crawlora_{platform}")),
        "RUST_EXAMPLE_URL": f"{repo}/blob/main/rust/examples/quick_start.rs",
        "MAVEN_COORDINATE": f"{maven_group}:{maven_artifact}:{version}",
        "MAVEN_ARTIFACT": maven_artifact,
        "REPOSITORY": repo,
        "DOCS_URL": f"{repo}/blob/main/docs/usage.md",
        "JS_EXAMPLE_URL": f"{repo}/blob/main/examples/javascript.mjs",
        "PYTHON_EXAMPLE_URL": f"{repo}/blob/main/examples/python.py",
        "PYTHON_HOWTO": (
            "## Track a domain's Bing ranking\n\n"
            f"The [CSV example]({repo}/blob/main/examples/bing_rank_csv.py) checks up to three pages at a fixed country and "
            "language. It records the first matching rank, or leaves it blank if the domain is outside the "
            "checked results. With the package installed and `CRAWLORA_API_KEY` set, run from the repository root:\n\n"
            "```sh\n"
            "python examples/bing_rank_csv.py 'open source web crawler' example.com > ranking.csv\n"
            "```\n\n"
            if platform == "bing" else ""
        ),
        "VERSION": version,
        "CONTRACT_REVISION": str(config.get("contract_revision") or version),
        "OPERATION_COUNT": str(len(operations)),
        "SEO_SUMMARY": public_api_summary(config),
        "SEO_KEYWORDS_JSON": json.dumps(seo_keywords(config), ensure_ascii=False),
        "ENDPOINT_TABLE": _endpoint_table(operations),
        "OPERATION_CATALOG": catalog,
        "JS_EXAMPLE": js_example.rstrip(),
        "PYTHON_EXAMPLE": py_example.rstrip(),
        "PHP_EXAMPLE": php_example,
        "JS_README_CALLS": _render_readme_calls(calls, "javascript", indent="", asynchronous=True),
        "PYTHON_README_CALLS": _render_readme_calls(calls, "python", indent="    "),
        "PYTHON_ASYNC_README_CALLS": _render_readme_calls(
            async_calls,
            "python",
            indent="        ",
            asynchronous=True,
        ),
        "PLATFORM_SPECIAL_NOTES": special_notes,
        "SYNC_CRON": sync_cron,
        "SYNC_UTC_TIME": sync_cron.split()[1].zfill(2) + ":" + sync_cron.split()[0].zfill(2),
        "NPM_OIDC_DISPATCH_INPUT": oidc_dispatch_input,
        "NPM_OIDC_VALIDATION_JOB": oidc_validation_job,
    }


def _template(template: Path, values: dict[str, str]) -> str:
    content = template.read_text(encoding="utf-8")
    for key, value in values.items():
        content = content.replace("{{" + key + "}}", value)
    return content


def _changelog(config: dict[str, Any], template: Path, values: dict[str, str]) -> str:
    """Render optional changelog history in caller-supplied newest-first order."""
    releases = config.get("releases")
    if not releases:
        return _template(template, values)
    if not isinstance(releases, list):
        raise ValueError("config['releases'] must be a list ordered newest first")

    sections: list[str] = []
    seen_versions: set[str] = set()
    for release in releases:
        if not isinstance(release, dict):
            raise ValueError("each config['releases'] entry must be an object")
        version = str(release.get("version") or "").strip()
        date = str(release.get("date") or "").strip()
        changes = release.get("changes")
        if not version or not date or not changes:
            raise ValueError("each release requires version, date, and at least one change")
        if version in seen_versions:
            raise ValueError(f"duplicate changelog release version: {version}")
        seen_versions.add(version)
        if isinstance(changes, str):
            changes = [changes]
        if not isinstance(changes, list) or any(not isinstance(change, str) or not change.strip() for change in changes):
            raise ValueError(f"changes for release {version} must be nonempty strings")
        bullets = "\n".join(f"- {change.strip()}" for change in changes)
        sections.append(f"## {version} — {date}\n\n{bullets}")
    return "# Changelog\n\n" + "\n\n".join(sections)


def emit(root: Path, config: dict[str, Any], spec: dict[str, Any], assets: Path) -> None:
    """Write public-facing docs, runnable examples, and release workflows."""
    root = Path(root)
    assets = Path(assets)
    platform = str(config["platform"])
    canonical_names = _canonical_method_names(spec, assets)
    operations = _operations(spec, platform, canonical_names)
    values = _values(config, operations)
    candidates = (
        assets / "templates" / "documentation",
        assets / "documentation",
        assets,
        Path(__file__).parent / "templates" / "documentation",
    )
    template_root = next(
        (candidate for candidate in candidates if (candidate / "README.md.tmpl").is_file()),
        candidates[-1],
    )

    template_map = {
        "README.md": "README.md.tmpl",
        "javascript/README.md": "javascript-README.md.tmpl",
        "python/README.md": "python-README.md.tmpl",
        "CHANGELOG.md": "CHANGELOG.md.tmpl",
        "LICENSE": "LICENSE.tmpl",
        "javascript/LICENSE": "LICENSE.tmpl",
        "python/LICENSE": "LICENSE.tmpl",
        ".gitignore": "gitignore.tmpl",
        "docs/usage.md": "usage.md.tmpl",
        ".github/workflows/ci.yml": "ci.yml.tmpl",
        ".github/workflows/release.yml": "release.yml.tmpl",
        ".github/workflows/sync-contract.yml": "sync-contract.yml.tmpl",
        ".github/workflows/context7-refresh.yml": "context7-refresh.yml.tmpl",
        "examples/javascript.mjs": "javascript-example.mjs.tmpl",
        "examples/python.py": "python-example.py.tmpl",
    }
    for output, template_name in template_map.items():
        # Earlier public package snapshots manage Context7 separately.
        if output == ".github/workflows/context7-refresh.yml" and not (template_root / template_name).is_file():
            continue
        target = root / output
        target.parent.mkdir(parents=True, exist_ok=True)
        if template_name == "javascript-example.mjs.tmpl":
            content = values["JS_EXAMPLE"] + "\n"
        elif template_name == "python-example.py.tmpl":
            content = values["PYTHON_EXAMPLE"] + "\n"
        elif output == "CHANGELOG.md":
            content = _changelog(config, template_root / template_name, values)
        else:
            surface = {
                "README.md": ("github", "repository"),
                "javascript/README.md": ("npm", "javascript"),
                "python/README.md": ("pypi", "python"),
            }.get(output)
            template_values = values
            if surface:
                source, language = surface
                template_values = {**values, "START_LINKS": start_links(source, platform, language)}
            content = _template(template_root / template_name, template_values)
        if re.search(r"\{\{[A-Z][A-Z_]*\}\}", content):
            raise ValueError(f"unresolved documentation template value in {template_name}")
        target.write_text(content.rstrip() + "\n", encoding="utf-8")
    if platform == "bing":
        source = template_root / "bing_rank_csv.py.tmpl"
        (root / "examples" / "bing_rank_csv.py").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
