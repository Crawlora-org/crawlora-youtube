"""Select one platform and its complete schema dependency graph."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator

PLATFORMS = {
    "sofascore": ("SofaScore", "SofascoreClient"),
    "flashscore": ("Flashscore", "FlashscoreClient"),
    "fotmob": ("FotMob", "FotMobClient"),
    "youtube": ("YouTube", "YouTubeClient"),
    "bbb": ("Better Business Bureau", "BBBClient"),
    "reddit": ("Reddit", "RedditClient"),
    "tiktok": ("TikTok", "TikTokClient"),
    "amazon": ("Amazon", "AmazonClient"),
    "imdb": ("IMDb", "IMDbClient"),
    "google": ("Google", "GoogleClient"),
    "bing": ("Bing", "BingClient"),
    "brave": ("Brave Search", "BraveClient"),
    "duckduckgo": ("DuckDuckGo", "DuckDuckGoClient"),
    "ebay": ("eBay", "EbayClient"),
    "googleplay": ("Google Play", "GooglePlayClient"),
    "appstore": ("App Store", "AppStoreClient"),
    "airbnb": ("Airbnb", "AirbnbClient"),
    "spotify": ("Spotify", "SpotifyClient"),
    "tiktok-mobile": ("TikTok Mobile", "TikTokMobileClient"),
    "xiaohongshu": ("Xiaohongshu", "XiaohongshuClient"),
    "rednote": ("RedNote", "RednoteClient"),
    "kick": ("Kick", "KickClient"),
    "wattpad": ("Wattpad", "WattpadClient"),
    "reelshort": ("ReelShort", "ReelShortClient"),
    "dramabox": ("DramaBox", "DramaBoxClient"),
    "wallapop": ("Wallapop", "WallapopClient"),
    "jumia": ("Jumia", "JumiaClient"),
    "cardmarket": ("Cardmarket", "CardmarketClient"),
    "fanduel": ("FanDuel", "FanDuelClient"),
    "fussballde": ("Fussball.de", "FussballdeClient"),
    "opendota": ("OpenDota", "OpenDotaClient"),
    "cricbuzz": ("Cricbuzz", "CricbuzzClient"),
    "gosugamers": ("GosuGamers", "GosuGamersClient"),
    "lolesports": ("LoL Esports", "LoLEsportsClient"),
    "vlr": ("VLR.gg", "VLRClient"),
    "bo3": ("BO3.gg", "BO3Client"),
    "modrinth": ("Modrinth", "ModrinthClient"),
    "openligadb": ("OpenLigaDB", "OpenLigaDBClient"),
    "speedrun": ("Speedrun.com", "SpeedrunClient"),
    "fortnite": ("Fortnite", "FortniteClient"),
    "lichess": ("Lichess", "LichessClient"),
    "liquipedia": ("Liquipedia", "LiquipediaClient"),
    "chesscom": ("Chess.com", "ChessComClient"),
    "nba": ("NBA", "NBAClient"),
    "faceit": ("FACEIT", "FaceitClient"),
    "mlb": ("MLB", "MLBClient"),
    "yahoo-sports": ("Yahoo Sports", "YahooSportsClient"),
    "yahoo-finance": ("Yahoo Finance", "YahooFinanceClient"),
    "draftkings": ("DraftKings", "DraftKingsClient"),
    "rottentomatoes": ("Rotten Tomatoes", "RottenTomatoesClient"),
    "x": ("X", "XClient"),
    "instagram": ("Instagram", "InstagramClient"),
    "linkedin": ("LinkedIn", "LinkedInClient"),
    "luma": ("Luma", "LumaClient"),
    "booksy": ("Booksy", "BooksyClient"),
    "fever": ("Fever", "FeverClient"),
    "boardgamegeek": ("BoardGameGeek", "BoardGameGeekClient"),
    "klook": ("Klook", "KlookClient"),
}
# TikTok's public API uses product-area tags for several operation groups. Keep
# those in the TikTok package while excluding neighboring products that share
# an operation-ID prefix (for example Amazon Jobs).
PLATFORM_TAG_ALIASES = {
    "tiktok": frozenset({"tiktok", "tiktok creative center", "tiktok popular trend", "tiktok top ads"}),
    "tiktok-mobile": frozenset({"tiktok", "tiktok-mobile"}),
    "fussballde": frozenset({"fussball.de", "fussballde"}),
    "lolesports": frozenset({"lol esports", "lolesports"}),
    "duckduckgo": frozenset({"duckduckgo", "duckduckgo search"}),
    "spotify": frozenset({"spotify", "spotifypodcasts"}),
    "speedrun": frozenset({"speedrun", "speedrun.com"}),
    "chesscom": frozenset({"chess.com", "chesscom"}),
    "yahoo-sports": frozenset({"yahoo sports", "yahoo-sports"}),
    "yahoo-finance": frozenset({"yahoo finance", "yahoo-finance"}),
    "draftkings": frozenset({"draftkings", "draftkings casino", "draftkings daily fantasy sports", "draftkings pick6", "draftkings predictions", "draftkings racing", "draftkings sportsbook"}),
    "rottentomatoes": frozenset({"rotten tomatoes", "rottentomatoes"}),
    "mlb": frozenset({"mlb"}),
    "x": frozenset({"x"}),
    "instagram": frozenset({"instagram"}),
    "linkedin": frozenset({"linkedin"}),
}
PLATFORM_EXCLUDED_TAGS = {
    "amazon": frozenset({"amazon jobs"}),
    "google": frozenset({"google jobs"}),
}
# Spotify Podcasts is served from a sibling path family and belongs in the
# Spotify package. TikTok Mobile uses the nested "/tiktok/mobile/" family.
# Other platforms own exactly "/<platform>/".
PLATFORM_PATH_PREFIXES = {
    "spotify": ("/spotify/", "/spotify-podcasts/"),
    "tiktok-mobile": ("/tiktok/mobile/",),
}
# Operations kept out of a package even if the public contract lists them
# again later. Google web search has no dependable upstream path, so the
# Google package must never pick it up through the daily contract sync.
PLATFORM_EXCLUDED_OPERATIONS = {
    "google": frozenset({"google-search"}),
}
PLATFORM_COVERAGE = {
    "sofascore": "live events, match details, lineups, statistics, tournaments, and player/team data",
    "flashscore": "scores, match details, competitions, teams, players, odds, and news",
    "fotmob": "leagues, matches, fixtures, teams, players, search, standings, news, and rankings",
    "youtube": "search, channels, videos, playlists, comments, captions, and transcripts",
    "bbb": "business search, profiles, complaints, reviews, categories, and ScamTracker reports",
    "reddit": "search, post and comment details, subreddit feeds, user history, domain listings, trends, and leads",
    "tiktok": "video, user, and hashtag search; profiles and posts; comments; trends; Creative Center; and Top Ads data",
    "amazon": "product search, suggestions, product details, and chart/category discovery",
    "imdb": "title and name search, charts, ratings, credits, awards, episodes, reviews, images, and title metadata",
    "google": "Maps search, places, reviews and photos; News; Trends; Finance quotes and markets; suggestions; videos; and jobs",
    "bing": "web, news, image, and video search plus query suggestions",
    "brave": "web, news, image, and video search plus query suggestions",
    "duckduckgo": "web, news, image, video, and shopping search plus query suggestions",
    "ebay": "listing search, item details, seller profiles, feedback and shops, and eBay Live streams",
    "googleplay": "app search, details, reviews, ratings, permissions, data safety, charts, similar apps, and developers",
    "appstore": "app search, details, reviews, ratings, privacy labels, version history, charts, editorial collections, and developers",
    "airbnb": "listing search, room details, calendars and reviews, and host profiles, listings and reviews",
    "spotify": "search, tracks, albums, artists, playlists, profiles, audiobooks, charts, and podcast shows and episodes",
    "tiktok-mobile": "mobile feed, search, video, creator, music, LIVE, and place endpoints",
    "xiaohongshu": "public explore feeds, note details, comments, and search suggestions",
    "rednote": "public explore feeds, note details, comments, and search suggestions",
    "kick": "channels, livestreams, clips, categories, search, and public mobile-app catalogues",
    "wattpad": "story, author, search, category, language, and public comment data",
    "reelshort": "title discovery, search, movie details, new releases, and public Fandom articles",
    "dramabox": "title discovery, categories, search, rankings, recommendations, and public title details",
    "wallapop": "public listing search, categories, filters, and item details",
    "jumia": "country and category discovery, product search, and product details",
    "cardmarket": "game and catalogue discovery, product lookup, and price guides",
    "fanduel": "public racing, casino catalogue, and research data",
    "fussballde": "amateur football clubs, players, matches, statistics, news, and federation data",
    "opendota": "Dota 2 matches, heroes, players, teams, leagues, statistics, and game constants",
    "cricbuzz": "cricket matches, schedules, news, rankings, series, and records",
    "gosugamers": "esports matches, results, tournaments, games, news, and articles",
    "lolesports": "leagues, schedules, live and completed events, teams, players, and game details",
    "vlr": "Valorant matches, events, results, rankings, statistics, news, and forum data",
    "bo3": "Counter-Strike and Valorant matches, teams, players, tournaments, rankings, news, and statistics",
    "modrinth": "project search and metadata, versions, dependencies, collections, organizations, and file compatibility",
    "openligadb": "sports and league discovery, fixtures, match results, standings, scorers, and team match history",
    "speedrun": "game and category discovery, leaderboards, records, variables, and run metadata",
    "fortnite": "public island discovery, genres, rankings, and engagement metrics",
    "lichess": "puzzles, tablebases, tournaments, cloud evaluations, and public event listings",
    "liquipedia": "wiki discovery, pages, search, categories, recent changes, links, and backlinks",
    "chesscom": "puzzles, player and club resources, tournaments, and public team matches",
    "nba": "games, standings, player and team statistics, play-by-play, and dashboards",
    "faceit": "leaderboards, players, teams, matches, tournaments, clips, hubs, and public game modes",
    "mlb": "game schedules and details, box scores, standings, player and team statistics, news, and league discovery",
    "yahoo-sports": "league, team, player, game, schedule, standings, rankings, and fantasy sports data",
    "yahoo-finance": "quotes, market data, company information, financial statements, calendars, and chart history",
    "draftkings": "public sportsbook, racing, daily fantasy, Pick6, casino, and prediction-market catalogues",
    "rottentomatoes": "movie and TV discovery, browse filters, critic profiles, reviews, and title details",
    "x": "post search and details, profile information, highlights, and public timeline data",
    "instagram": "public profile, post, comment, and Reels data",
    "linkedin": "public company and product catalogue data",
    "luma": "public event, calendar, category, and place discovery",
    "booksy": "public business search, categories, services, and reviews",
    "fever": "public event and experience discovery, cities, and venues",
    "boardgamegeek": "public game, geeklist, review, thread, and taxonomy data",
    "klook": "public activity and attraction discovery, destinations, and reviews",
}
HTTP_METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch"})


def config_for(platform: str, *, version: str = "0.1.0", revision: str = "") -> dict:
    if platform not in PLATFORMS:
        raise ValueError(f"unsupported platform: {platform}")
    display, cls = PLATFORMS[platform]
    coverage = PLATFORM_COVERAGE.get(platform, f"the supported {display} endpoints")
    java_description = (
        f"Java client for Crawlora's hosted {display} API. Access {coverage}. "
        "Requires a Crawlora API key."
    )
    if platform == "bing":
        java_description = (
            "Java client for Crawlora's hosted Bing Search API. Get structured web, news, image, and video "
            "results plus query suggestions for keyword monitoring and search research. Requires a Crawlora API key."
        )
    return {
        "platform": platform,
        "display_name": display,
        "group_name": {
            "tiktok-mobile": "tiktokMobile",
            "yahoo-sports": "yahooSports",
            "yahoo-finance": "yahooFinance",
        }.get(platform, platform),
        "api_path_prefix": PLATFORM_PATH_PREFIXES.get(platform, ("/" + platform + "/",))[0],
        "class_name": cls,
        "async_class_name": "Async" + cls,
        "npm_name": "@crawlora-org/" + platform,
        "python_name": "crawlora-" + platform,
        "module_name": "crawlora_" + platform.replace("-", "_"),
        "golang_module_name": "github.com/Crawlora-org/crawlora-" + platform,
        "golang_version": version,
        "ruby_gem_name": "crawlora-" + platform,
        "php_package_name": "crawlora/" + platform,
        "rust_crate_name": "crawlora-" + platform,
        "rust_module_name": "crawlora_" + platform.replace("-", "_"),
        "maven_group_id": "net.crawlora",
        "maven_artifact_id": "crawlora-" + platform,
        "coverage_summary": coverage,
        "java_description": java_description,
        "general_sdk_version": "1.50.0-sdk.1",
        "repository": "https://github.com/Crawlora-org/crawlora-" + platform,
        # Composer publishes from the multi-language platform repository.
        "php_repository": "https://github.com/Crawlora-org/crawlora-" + platform,
        "version": version,
        "contract_revision": revision,
    }


def refs(value: object) -> Iterator[str]:
    if isinstance(value, dict):
        if "$ref" in value:
            yield value["$ref"]
        for child in value.values():
            yield from refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from refs(child)


def operation_ids(spec: dict) -> set[str]:
    return {
        op["operationId"]
        for methods in spec["paths"].values()
        for method, op in methods.items()
        if method in HTTP_METHODS
    }


def select(spec: dict, platform: str) -> dict:
    """Preserve wire contracts; normalize tags for concise client method names."""
    config_for(platform)
    if spec.get("swagger") != "2.0":
        raise ValueError("expected a Swagger 2 public contract")
    paths: dict = {}
    seen: set[str] = set()
    for path, methods in sorted(spec["paths"].items()):
        for method, original in sorted(methods.items()):
            if method not in HTTP_METHODS or not isinstance(original, dict):
                continue
            identifier = original.get("operationId", "")
            if original.get("deprecated"):
                continue
            tags = {str(tag).strip().lower() for tag in original.get("tags", []) if str(tag).strip()}
            allowed_tags = PLATFORM_TAG_ALIASES.get(platform, frozenset({platform}))
            if tags.intersection(PLATFORM_EXCLUDED_TAGS.get(platform, frozenset())):
                continue
            if identifier in PLATFORM_EXCLUDED_OPERATIONS.get(platform, frozenset()):
                continue
            prefixes = PLATFORM_PATH_PREFIXES.get(platform, ("/" + platform + "/",))
            path_matches = path.startswith(prefixes)
            tag_matches = bool(tags.intersection(allowed_tags))
            if not isinstance(identifier, str) or not identifier.startswith(platform + "-"):
                # A nested client may share its upstream tag with a parent
                # platform. Its explicit path prefix scopes the package; the
                # shared tag alone must not claim the parent operations.
                if path_matches or (tag_matches and platform not in PLATFORM_PATH_PREFIXES):
                    raise ValueError(
                        f"unexpected operation ID for {platform} operation at {path}: {identifier!r}"
                    )
                continue
            if not path_matches:
                raise ValueError(f"unexpected path for {identifier}: {path}")
            if tags and tags.isdisjoint(allowed_tags):
                raise ValueError(f"unexpected tag for {identifier}: {sorted(tags)}")
            if identifier in seen:
                raise ValueError(f"duplicate operation: {identifier}")
            seen.add(identifier)
            op = copy.deepcopy(original)
            op["tags"] = [platform]
            paths.setdefault(path, {})[method] = op
    if not paths:
        raise ValueError(f"no public operations found for {platform}")

    result = {k: copy.deepcopy(v) for k, v in spec.items()
              if k not in {"paths", "definitions", "parameters", "responses", "securityDefinitions", "tags"}}
    result["paths"] = paths
    result["tags"] = [{"name": platform}]
    # Include references transitively, retaining cycles and failing on dangling
    # or external refs instead of silently weakening generated client types.
    queue = list(refs(paths))
    included: set[str] = set()
    while queue:
        ref = queue.pop()
        if ref in included:
            continue
        tokens = ref.split("/")
        if len(tokens) != 3 or tokens[0] != "#" or tokens[1] not in {"definitions", "parameters", "responses"}:
            raise ValueError(f"unsupported schema reference: {ref}")
        section, encoded = tokens[1:]
        name = encoded.replace("~1", "/").replace("~0", "~")
        try:
            node = spec[section][name]
        except KeyError as exc:
            raise ValueError(f"dangling schema reference: {ref}") from exc
        included.add(ref)
        result.setdefault(section, {})[name] = copy.deepcopy(node)
        queue.extend(refs(node))
    result.setdefault("definitions", {})
    security = set()
    for methods in paths.values():
        for op in methods.values():
            for entry in op.get("security", spec.get("security", [])):
                security.update(entry)
    result["securityDefinitions"] = {}
    for name in sorted(security):
        if name not in spec.get("securityDefinitions", {}):
            raise ValueError(f"missing security definition: {name}")
        result["securityDefinitions"][name] = copy.deepcopy(spec["securityDefinitions"][name])
    return result


def dumps(value: dict) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
