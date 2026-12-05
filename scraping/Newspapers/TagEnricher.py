import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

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

NON_INFORMATIVE_TAGS = {
    "actualidad",
    "general",
    "noticias",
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

DEFAULT_RELATIONS_URL = (
    "https://raw.githubusercontent.com/Alfesito/ES-News-Topics/"
    "refs/heads/main/tags_json/tag_relations.json"
)
DEFAULT_RELATIONS_PATH = (
    Path(__file__).resolve().parents[2] / "tags_json" / "tag_relations.json"
)

_NOISE_TAG_PATTERNS = (
    re.compile(r"\bnewsletter\b"),
    re.compile(r"\bdestacada\b"),
    re.compile(r"\bsuscripcion\b"),
    re.compile(r"^\d{1,4}$"),
)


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

    first_word = (
        words[0]
        if len(words[0]) > 1 and words[0].isupper()
        else words[0].capitalize()
    )
    capitalized = [first_word]
    for word in words[1:]:
        if word.lower() in lowercase_words:
            capitalized.append(word.lower())
        elif word.isdigit():
            capitalized.append(word)
        elif len(word) > 1 and word.isupper():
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
    """Normaliza, filtra e infiere tags con evidencia textual explicable.

    Los tags explícitos del periódico tienen prioridad. Los tags inferidos solo
    proceden de un catálogo con frecuencia mínima y necesitan coincidencias
    suficientes en título, subtítulo o cuerpo.
    """

    MIN_CATALOG_FREQUENCY = 2
    MIN_INFERRED_SCORE = 35
    MAX_INFERRED_TAGS = 8
    EVIDENCE_POINTS = {
        "publisher_tag": 100,
        "title": 45,
        "subtitle": 25,
        "body": 10,
        "catalog_match": 5,
    }
    GENERIC_TAG_MIN_FIELDS = 2
    AMBIGUOUS_SHORT_TAG_MIN_FIELDS = 2
    _relations_cache: Dict[
        str, Tuple[Dict[str, List[str]], Dict[str, int]]
    ] = {}

    def __init__(self, json_url: str = None, relations_path: str = None):
        self.json_url = json_url or DEFAULT_RELATIONS_URL
        self.relations_path = (
            Path(relations_path)
            if relations_path
            else (DEFAULT_RELATIONS_PATH if json_url is None else None)
        )
        self.tag_relations: Dict[str, List[str]] = {}
        self.tag_frequency: Dict[str, int] = {}
        self.tag_catalog: Dict[str, str] = {}
        self.candidates_by_first_token = defaultdict(list)
        self.tag_relations = self._load_tag_relations()
        self._build_catalog()
        print(f"🔧 TagEnricher inicializado con {len(self.tag_catalog)} tags")

    @staticmethod
    def _parse_payload(data: object) -> Tuple[Dict[str, List[str]], Dict[str, int]]:
        """Acepta las versiones históricas de tag_relations.json."""
        if not isinstance(data, dict):
            return {}, {}

        relations: Dict[str, List[str]] = {}
        frequencies: Dict[str, int] = {}

        direct_relations = data.get("direct_relations")
        if isinstance(direct_relations, dict):
            relations = {
                tag: related
                for tag, related in direct_relations.items()
                if isinstance(tag, str)
                and isinstance(related, list)
                and all(isinstance(item, str) for item in related)
            }

        tag_stats = data.get("tag_stats")
        if isinstance(tag_stats, dict):
            for tag, stats in tag_stats.items():
                if not isinstance(tag, str) or not isinstance(stats, dict):
                    continue
                related = stats.get("related_tags", [])
                if not isinstance(related, list):
                    continue
                relations.setdefault(tag, related)
                frequency = stats.get("frequency")
                if isinstance(frequency, int) and frequency >= 0:
                    frequencies[_key(tag)] = frequency
        elif isinstance(tag_stats, list):
            for item in tag_stats:
                if not isinstance(item, dict):
                    continue
                tag = item.get("tag")
                related = item.get("related_tags", [])
                if not isinstance(tag, str) or not isinstance(related, list):
                    continue
                relations.setdefault(tag, related)
                frequency = item.get("frequency")
                if isinstance(frequency, int) and frequency >= 0:
                    frequencies[_key(tag)] = frequency

        if not relations and not frequencies:
            print("⚠️ Estructura de tag_relations no reconocida")
        return relations, frequencies

    def _load_payload(self) -> object:
        if self.relations_path and self.relations_path.exists():
            try:
                with self.relations_path.open("r", encoding="utf-8") as file:
                    return json.load(file)
            except Exception as error:
                print(f"⚠️ Error leyendo {self.relations_path}: {error}")

        if not self.json_url:
            return {}

        import requests

        response = requests.get(self.json_url, timeout=10)
        response.raise_for_status()
        return response.json()

    def _load_tag_relations(self, refresh: bool = False) -> Dict[str, List[str]]:
        source_key = str(self.relations_path or self.json_url)
        if not refresh and source_key in self._relations_cache:
            relations, frequencies = self._relations_cache[source_key]
            self.tag_frequency = dict(frequencies)
            return {tag: list(related) for tag, related in relations.items()}

        try:
            relations, frequencies = self._parse_payload(self._load_payload())
            self._relations_cache[source_key] = (relations, frequencies)
            self.tag_frequency = dict(frequencies)
            return {tag: list(related) for tag, related in relations.items()}
        except Exception as error:
            print(f"❌ Error cargando tag_relations.json: {error}")
            self.tag_frequency = {}
            return {}

    @staticmethod
    def _is_ignored_key(tag_key: str) -> bool:
        if not tag_key:
            return True
        if tag_key in NON_INFORMATIVE_TAGS:
            return True
        return any(pattern.search(tag_key) for pattern in _NOISE_TAG_PATTERNS)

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
            if self._is_ignored_key(tag_key):
                return
            if self.tag_frequency and (
                self.tag_frequency.get(tag_key, 0) < self.MIN_CATALOG_FREQUENCY
            ):
                return
            display = _capitalize_tag(tag.strip())
            if tag_key in DISPLAY_OVERRIDES:
                display = DISPLAY_OVERRIDES[tag_key]
            current = catalog.get(tag_key)
            catalog[tag_key] = (
                self._prefer_display(current, display) if current else display
            )

        # Si hay frecuencias, solo los tags observados con suficiente apoyo
        # forman parte del vocabulario inferible. Las relaciones no son
        # sinónimos y no deben convertir todos sus extremos en candidatos.
        if self.tag_frequency:
            source_tags = [
                tag
                for tag in self.tag_relations
                if self.tag_frequency.get(_key(tag), 0)
                >= self.MIN_CATALOG_FREQUENCY
            ]
        else:
            source_tags = {
                tag
                for main_tag, related_tags in self.tag_relations.items()
                for tag in (main_tag, *related_tags)
            }
        for tag_key in source_tags:
            add_tag(tag_key)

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
            if tag_key in self.tag_catalog or self._is_ignored_key(tag_key):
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

    def _text_evidence(
        self,
        evidence,
        candidate_index,
    ) -> Dict[str, Dict[str, int]]:
        """Devuelve campos y número de coincidencias no solapadas por candidato."""
        result: Dict[str, Dict[str, int]] = defaultdict(dict)
        for field_name, text in evidence:
            matches = self._find_matches(_tokens(text), candidate_index)
            for tag_key, spans in matches.items():
                if self._has_unshadowed_match(tag_key, spans, matches):
                    result[tag_key][field_name] = len(spans)
        return result

    def _inferred_score(self, tag_key: str, fields: Dict[str, int]) -> int:
        score = 0
        for field_name, occurrences in fields.items():
            if field_name == "body":
                score += self.EVIDENCE_POINTS[field_name] * min(occurrences, 3)
            else:
                score += self.EVIDENCE_POINTS[field_name]
        if tag_key in self.tag_catalog:
            score += self.EVIDENCE_POINTS["catalog_match"]
        return score

    def _qualifies_as_inferred(self, tag_key: str, fields: Dict[str, int]) -> bool:
        if not fields:
            return False
        field_names = set(fields)
        score = self._inferred_score(tag_key, fields)

        if tag_key in GENERIC_TAGS:
            return len(field_names) >= self.GENERIC_TAG_MIN_FIELDS

        tokens = tag_key.split()
        is_ambiguous_short = (
            len(tokens) == 1
            and len(tokens[0]) <= 3
            and tag_key not in SHORT_TAG_ALLOWLIST
        )
        if is_ambiguous_short:
            return len(field_names) >= self.AMBIGUOUS_SHORT_TAG_MIN_FIELDS

        return score >= self.MIN_INFERRED_SCORE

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
            if self._is_ignored_key(tag_key):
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
            ("title", title if isinstance(title, str) else ""),
            ("subtitle", subtitle if isinstance(subtitle, str) else ""),
            ("body", body if isinstance(body, str) else ""),
        )
        text_evidence = self._text_evidence(evidence, candidate_index)
        inferred_keys = {
            tag_key
            for tag_key, fields in text_evidence.items()
            if tag_key not in explicit_tags
            and self._qualifies_as_inferred(tag_key, fields)
        }

        ordered_inferred = sorted(
            inferred_keys,
            key=lambda tag_key: (
                -self._inferred_score(tag_key, text_evidence[tag_key]),
                tag_key,
            ),
        )
        inferred_keys = set(ordered_inferred[: self.MAX_INFERRED_TAGS])
        candidate_keys = set(explicit_tags) | inferred_keys
        output_keys = {
            tag_key
            for tag_key in candidate_keys
            if not (
                tag_key not in text_evidence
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
                -scores[tag_key]
                - self._inferred_score(tag_key, text_evidence.get(tag_key, {})),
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
