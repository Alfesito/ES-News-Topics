import re
import unicodedata
from collections import defaultdict
from typing import Dict, List, Tuple

import requests


GENERIC_TAGS = {
    "actualidad",
    "cultura",
    "deportes",
    "economia",
    "espana",
    "general",
    "internacional",
    "mundo",
    "noticias",
    "politica",
    "sociedad",
    "ultima hora",
}

SHORT_TAG_ALLOWLIST = {
    "ee uu",
    "erc",
    "ia",
    "onu",
    "otan",
    "pce",
    "pib",
    "pnv",
    "pp",
    "psoe",
    "ue",
    "vox",
}

DISPLAY_OVERRIDES = {
    "ee uu": "EE. UU.",
    "erc": "ERC",
    "ia": "IA",
    "onu": "ONU",
    "otan": "OTAN",
    "pce": "PCE",
    "pib": "PIB",
    "pnv": "PNV",
    "pp": "PP",
    "psoe": "PSOE",
    "ue": "UE",
    "vox": "Vox",
}


def _tokens(text: str) -> List[str]:
    """Devuelve tokens comparables sin diferencias de mayúsculas ni tildes."""
    if not isinstance(text, str):
        return []

    normalized = unicodedata.normalize("NFKD", text).casefold()
    normalized = "".join(
        char for char in normalized if unicodedata.category(char) != "Mn"
    )
    return re.findall(r"[a-z0-9]+", normalized)


def _key(text: str) -> str:
    tokens = _tokens(text)
    if tokens == ["eeuu"]:
        tokens = ["ee", "uu"]
    return " ".join(tokens)


def _capitalize_tag(tag: str) -> str:
    lowercase_words = {
        "a", "al", "con", "de", "del", "e", "el", "en", "la", "las",
        "los", "o", "para", "por", "u", "un", "una", "y",
    }
    words = tag.split()
    if not words:
        return ""

    capitalized = [words[0].capitalize()]
    for word in words[1:]:
        if word.lower() in lowercase_words:
            capitalized.append(word.lower())
        elif word.isdigit():
            capitalized.append(word)
        else:
            capitalized.append(word.capitalize())
    return " ".join(capitalized)


def _display_quality(value: str) -> Tuple[int, int, int]:
    accent_count = sum(
        unicodedata.category(char) == "Mn"
        for char in unicodedata.normalize("NFD", value)
    )
    title_case = int(value == _capitalize_tag(value))
    uppercase_count = sum(char.isupper() for char in value)
    return accent_count, title_case, uppercase_count


class TagEnricher:
    """Añade etiquetas de un vocabulario local con coincidencia por frases."""

    MIN_INFERRED_SCORE = 30
    EVIDENCE_POINTS = {
        "publisher_tag": 35,
        "title": 30,
        "subtitle": 18,
        "body": 8,
        "catalog_match": 10,
    }
    GENERIC_TAG_PENALTY = 25
    AMBIGUOUS_SHORT_TAG_PENALTY = 20
    _relations_cache: Dict[str, Dict[str, List[str]]] = {}

    def __init__(self, json_url: str = None):
        if json_url is None:
            json_url = (
                "https://raw.githubusercontent.com/Alfesito/ES-News-Topics/"
                "refs/heads/main/tags_json/tag_relations.json"
            )

        self.json_url = json_url
        self.tag_relations: Dict[str, List[str]] = {}
        self.tag_catalog: Dict[str, str] = {}
        self.candidates_by_first_token = defaultdict(list)
        self.tag_relations = self._load_tag_relations()
        self._build_catalog()
        print(f"🔧 TagEnricher inicializado con {len(self.tag_catalog)} tags")

    def _load_tag_relations(self, refresh: bool = False) -> Dict[str, List[str]]:
        if not refresh and self.json_url in self._relations_cache:
            return {
                tag: list(related)
                for tag, related in self._relations_cache[self.json_url].items()
            }

        try:
            response = requests.get(self.json_url, timeout=10)
            response.raise_for_status()
            data = response.json()

            direct_relations = data.get("direct_relations")
            if isinstance(direct_relations, dict):
                relations = {
                    tag: related
                    for tag, related in direct_relations.items()
                    if isinstance(tag, str) and isinstance(related, list)
                }
                self._relations_cache[self.json_url] = relations
                return {tag: list(related) for tag, related in relations.items()}

            tag_stats = data.get("tag_stats")
            if isinstance(tag_stats, dict):
                relations = {
                    tag: stats.get("related_tags", [])
                    for tag, stats in tag_stats.items()
                    if isinstance(tag, str)
                    and isinstance(stats, dict)
                    and isinstance(stats.get("related_tags", []), list)
                }
                self._relations_cache[self.json_url] = relations
                return {tag: list(related) for tag, related in relations.items()}

            if isinstance(tag_stats, list):
                relations = {
                    item["tag"]: item["related_tags"]
                    for item in tag_stats
                    if isinstance(item, dict)
                    and isinstance(item.get("tag"), str)
                    and isinstance(item.get("related_tags"), list)
                }
                self._relations_cache[self.json_url] = relations
                return {tag: list(related) for tag, related in relations.items()}

            print("⚠️ Estructura de tag_relations no reconocida")
            return {}
        except Exception as error:
            print(f"❌ Error cargando tag_relations.json: {error}")
            return {}

    def _prefer_display(self, current: str, candidate: str) -> str:
        if _display_quality(candidate) > _display_quality(current):
            return candidate
        return current

    def _build_catalog(self) -> None:
        catalog: Dict[str, str] = {}

        def add_tag(tag: object) -> None:
            if not isinstance(tag, str) or not tag.strip():
                return
            tag_key = _key(tag)
            if not tag_key:
                return
            display = _capitalize_tag(tag.strip())
            if tag_key in DISPLAY_OVERRIDES:
                display = DISPLAY_OVERRIDES[tag_key]
            current = catalog.get(tag_key)
            catalog[tag_key] = (
                self._prefer_display(current, display) if current else display
            )

        for main_tag, related_tags in self.tag_relations.items():
            add_tag(main_tag)
            for related_tag in related_tags:
                add_tag(related_tag)

        candidates_by_first_token = defaultdict(list)
        for tag_key in catalog:
            phrase_tokens = tuple(tag_key.split())
            if phrase_tokens:
                candidates_by_first_token[phrase_tokens[0]].append(
                    (phrase_tokens, tag_key)
                )

        for candidates in candidates_by_first_token.values():
            candidates.sort(key=lambda item: (-len(item[0]), item[1]))

        self.tag_catalog = catalog
        self.candidates_by_first_token = candidates_by_first_token

    def _candidate_index_for(self, extra_tag_keys) -> Dict[str, list]:
        candidate_index = defaultdict(list)
        for first_token, candidates in self.candidates_by_first_token.items():
            candidate_index[first_token].extend(candidates)

        for tag_key in extra_tag_keys:
            if tag_key in self.tag_catalog:
                continue
            phrase_tokens = tuple(tag_key.split())
            if phrase_tokens:
                candidate_index[phrase_tokens[0]].append((phrase_tokens, tag_key))

        return candidate_index

    def _find_matches(
        self,
        tokens: List[str],
        candidate_index=None,
    ) -> Dict[str, List[Tuple[int, int]]]:
        """Busca todas las frases con un índice por primer token."""
        candidate_index = candidate_index or self.candidates_by_first_token
        matches: Dict[str, List[Tuple[int, int]]] = defaultdict(list)
        for start, first_token in enumerate(tokens):
            for phrase_tokens, tag_key in candidate_index.get(first_token, ()):
                end = start + len(phrase_tokens)
                if tuple(tokens[start:end]) == phrase_tokens:
                    matches[tag_key].append((start, end))
        return matches

    @staticmethod
    def _has_unshadowed_match(
        tag_key: str,
        tag_spans: List[Tuple[int, int]],
        matches: Dict[str, List[Tuple[int, int]]],
    ) -> bool:
        for start, end in tag_spans:
            covered_by_longer_tag = any(
                len(other_key.split()) > len(tag_key.split())
                and other_start <= start
                and other_end >= end
                and (other_start < start or other_end > end)
                for other_key, other_spans in matches.items()
                for other_start, other_end in other_spans
            )
            if not covered_by_longer_tag:
                return True
        return False

    def _matched_tag_keys(self, text: str, candidate_index=None) -> set:
        matches = self._find_matches(_tokens(text), candidate_index)
        return {
            tag_key
            for tag_key, spans in matches.items()
            if self._has_unshadowed_match(tag_key, spans, matches)
        }

    @staticmethod
    def _is_subphrase(short_key: str, long_key: str) -> bool:
        short_tokens = tuple(short_key.split())
        long_tokens = tuple(long_key.split())
        return (
            len(short_tokens) < len(long_tokens)
            and any(
                long_tokens[index:index + len(short_tokens)] == short_tokens
                for index in range(len(long_tokens) - len(short_tokens) + 1)
            )
        )

    def _display_tag(self, tag_key: str, fallback: str = "") -> str:
        if tag_key in DISPLAY_OVERRIDES:
            return DISPLAY_OVERRIDES[tag_key]
        if tag_key in self.tag_catalog:
            return self.tag_catalog[tag_key]
        return _capitalize_tag(fallback.strip()) if fallback else _capitalize_tag(tag_key)

    def enrich_tags(
        self,
        existing_tags: List[str],
        title: str,
        subtitle: str,
        body: str = "",
    ) -> List[str]:
        title_text = title if isinstance(title, str) else ""
        if not isinstance(existing_tags, list):
            existing_tags = []

        scores: Dict[str, int] = defaultdict(int)
        explicit_tags: Dict[str, str] = {}
        source_order: Dict[str, int] = {}

        for index, tag in enumerate(existing_tags):
            if not isinstance(tag, str) or not tag.strip():
                continue
            tag_key = _key(tag)
            if not tag_key:
                continue
            display = self._display_tag(tag_key, tag)
            current = explicit_tags.get(tag_key)
            explicit_tags[tag_key] = (
                self._prefer_display(current, display) if current else display
            )
            scores[tag_key] += self.EVIDENCE_POINTS["publisher_tag"]
            source_order.setdefault(tag_key, index)

        candidate_index = self._candidate_index_for(explicit_tags)
        evidence = (
            (title, self.EVIDENCE_POINTS["title"]),
            (subtitle, self.EVIDENCE_POINTS["subtitle"]),
            (body, self.EVIDENCE_POINTS["body"]),
        )
        matched_text_keys = set()
        for text, points in evidence:
            for tag_key in self._matched_tag_keys(text, candidate_index):
                scores[tag_key] += points
                matched_text_keys.add(tag_key)

        for tag_key in matched_text_keys:
            if tag_key in self.tag_catalog:
                scores[tag_key] += self.EVIDENCE_POINTS["catalog_match"]

        candidate_keys = set(explicit_tags) | matched_text_keys
        for tag_key in candidate_keys:
            if tag_key in GENERIC_TAGS:
                scores[tag_key] -= self.GENERIC_TAG_PENALTY
            if len(tag_key) <= 3 and tag_key not in SHORT_TAG_ALLOWLIST:
                scores[tag_key] -= self.AMBIGUOUS_SHORT_TAG_PENALTY

        inferred_keys = {
            tag_key
            for tag_key in matched_text_keys
            if scores[tag_key] >= self.MIN_INFERRED_SCORE
        }

        candidate_keys = set(explicit_tags) | inferred_keys
        output_keys = {
            tag_key
            for tag_key in candidate_keys
            if not (
                tag_key not in matched_text_keys
                and any(
                    self._is_subphrase(tag_key, longer_key)
                    for longer_key in candidate_keys
                    if longer_key != tag_key
                )
            )
        }
        ordered_keys = sorted(
            output_keys,
            key=lambda tag_key: (
                -scores[tag_key],
                source_order.get(tag_key, len(existing_tags)),
                tag_key,
            ),
        )
        result = [
            explicit_tags.get(tag_key, self._display_tag(tag_key))
            for tag_key in ordered_keys
        ]

        tags_found = len(output_keys - set(explicit_tags))
        if tags_found:
            print(
                f"📌 '{title_text[:40]}...' → +{tags_found} tags | Total: {len(result)}"
            )
        return result

    def reload_relations(self):
        self.tag_relations = self._load_tag_relations(refresh=True)
        self._build_catalog()
