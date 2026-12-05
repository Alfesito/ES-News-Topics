#!/usr/bin/env python3
"""
Google Trends + X Trends + Tags de Noticias España
IDs: 1-99=Google (24h/4h) | 100+=X Trends | 200+=Tags Noticias
Campos: id, title, source, volume, timeframe, news_count
"""

import json
from datetime import datetime, timezone
import asyncio
from playwright.async_api import async_playwright
import re
import requests
import math
from pathlib import Path
from difflib import SequenceMatcher
from collections import Counter, defaultdict
import unicodedata

# LISTA DE TÉRMINOS EXCLUIDOS
EXCLUDED_TERMS = ['As', 'La 1', 'Marca', 'Sport', 'Internacional', 'B50m']
TREND_RANK_WEIGHTS = {
    'article_prevalence': 0.45,
    'mean_confidence': 0.25,
    'outlet_diversity': 0.15,
    'recency': 0.10,
    'google_x_signal': 0.05,
}
TAG_DISPLAY_OVERRIDES = {
    'ee uu': 'EE. UU.', 'erc': 'ERC', 'ia': 'IA', 'onu': 'ONU',
    'otan': 'OTAN', 'pce': 'PCE', 'pib': 'PIB', 'pnv': 'PNV',
    'pp': 'PP', 'psoe': 'PSOE', 'ue': 'UE', 'vox': 'Vox',
}

def similar(a, b):
    """Calcula similitud entre dos strings"""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def fetch_news_24h(url):
    """Descarga y parsea el JSON de noticias 24h"""
    try:
        print(f"📰 Descargando noticias desde: {url}")
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        news_data = response.json()
        print(f"✅ {len(news_data)} noticias cargadas")
        return news_data
    except Exception as e:
        print(f"❌ Error descargando noticias: {str(e)}")
        return []


def normalize_for_comparison(text):
    """
    Normaliza texto para comparación eliminando tildes y diacríticos.
    'Nicolás' -> 'nicolas' (para comparación)
    """
    if not isinstance(text, str):
        return ''
    text = unicodedata.normalize('NFKD', text)
    text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
    return text.lower()


def normalize_title(title):
    """
    Normaliza título eliminando tildes y convirtiendo a minúsculas para comparación.
    """
    text = unicodedata.normalize('NFD', title)
    text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
    return text.lower().strip()


def normalized_key(text):
    """Clave para tags: ignora tildes, caja y puntuación, pero no subcadenas."""
    tokens = re.findall(r'\w+', normalize_for_comparison(text))
    if tokens == ['eeuu']:
        tokens = ['ee', 'uu']
    return ' '.join(tokens)


def normalized_tokens(text):
    return tuple(normalized_key(text).split())


def contains_phrase(text_tokens, phrase_tokens):
    if not phrase_tokens or len(phrase_tokens) > len(text_tokens):
        return False
    width = len(phrase_tokens)
    return any(
        text_tokens[index:index + width] == phrase_tokens
        for index in range(len(text_tokens) - width + 1)
    )


def is_subphrase_tag(short_key, long_key):
    short_tokens = tuple(short_key.split())
    long_tokens = tuple(long_key.split())
    return (
        len(short_tokens) < len(long_tokens)
        and contains_phrase(long_tokens, short_tokens)
    )


def article_identity(article, index):
    stable_id = article.get('url') or article.get('id')
    if stable_id:
        return str(stable_id)
    fallback = '|'.join(
        str(article.get(key) or '') for key in ('newspaper', 'date', 'title')
    ).strip('|')
    return fallback or f'article:{index}'


def article_evidence(article, index, confidence):
    return {
        'key': article_identity(article, index),
        'newspaper': str(article.get('newspaper') or ''),
        'date': article.get('date') or article.get('scraped_at', ''),
        'confidence': max(0.0, min(1.0, float(confidence))),
    }


def trend_sources(trend):
    sources = set(trend.get('_trend_signals', []))
    source = trend.get('source')
    if isinstance(source, str) and source:
        sources.add(source)
    merged_sources = trend.get('merged_sources', [])
    if isinstance(merged_sources, list):
        sources.update(source for source in merged_sources if isinstance(source, str))
    return sources


def merge_trend_evidence(trends):
    evidence_by_key = {}
    signals = set()
    for trend in trends:
        signals.update(trend_sources(trend))
        for item in trend.get('_article_evidence', []):
            key = item.get('key')
            if not key:
                continue
            previous = evidence_by_key.get(key)
            if previous is None or item.get('confidence', 0) > previous.get('confidence', 0):
                evidence_by_key[key] = item
    return list(evidence_by_key.values()), signals


def parse_article_datetime(value):
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        except ValueError:
            return None
    else:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def evidence_recency(item, now):
    parsed = parse_article_datetime(item.get('date'))
    if parsed is None:
        return None
    age_hours = max(0.0, (now - parsed).total_seconds() / 3600)
    return math.exp(-age_hours / 24)


def capitalize_title(title):
    """
    Capitaliza correctamente un título:
    - Primera letra de cada palabra en mayúscula
    - Excepto preposiciones/artículos (a menos que sean primera palabra)
    """
    lowercase_words = {'de', 'del', 'la', 'el', 'los', 'las', 'y', 'en', 'un', 'una', 
                       'con', 'por', 'para', 'al', 'a', 'o', 'u', 'e'}

    words = title.split()
    capitalized = []

    for i, word in enumerate(words):
        if i == 0:
            capitalized.append(word.capitalize())
        elif word.isdigit():
            capitalized.append(word)
        elif word.lower() in lowercase_words:
            capitalized.append(word.lower())
        else:
            capitalized.append(word.capitalize())

    return ' '.join(capitalized)


def should_exclude_trend(title, excluded_terms=EXCLUDED_TERMS):
    """
    Verifica si un trend debe ser excluido basándose en una lista de términos.
    Compara normalizando (sin tildes, minúsculas) y busca coincidencias exactas.
    Usa límites de palabra que funcionan con caracteres acentuados.
    """
    title_normalized = normalize_for_comparison(title)
    
    for term in excluded_terms:
        term_normalized = normalize_for_comparison(term)
        # Patrón que busca palabra completa con límites: inicio/fin string, espacio, o puntuación
        # Esto funciona correctamente con caracteres normalizados
        pattern = r'(?:^|\s|[,;:.!?\-])' + re.escape(term_normalized) + r'(?:\s|[,;:.!?\-]|$)'
        if re.search(pattern, ' ' + title_normalized + ' '):
            return True
    
    return False


def filter_excluded_trends(trends, excluded_terms=EXCLUDED_TERMS):
    """
    Filtra trends que contengan términos excluidos.
    """
    filtered = []
    excluded_count = 0
    
    for trend in trends:
        if should_exclude_trend(trend['title'], excluded_terms):
            excluded_count += 1
            print(f"  ❌ Excluido: '{trend['title']}'")
        else:
            filtered.append(trend)
    
    if excluded_count > 0:
        print(f"🚫 {excluded_count} trends excluidos por filtro")
    
    return filtered


def extract_keywords(title):
    """
    Extrae palabras clave significativas de un título.
    """
    stopwords = {'el', 'la', 'los', 'las', 'de', 'del', 'y', 'en', 'un', 'una', 
                 'es', 'por', 'con', 'para', 'al', 'a', 'o', 'que', 'se', 'su'}

    normalized = normalize_title(title)
    words = re.findall(r'\b\w+\b', normalized)
    keywords = {w for w in words if w not in stopwords and len(w) > 2}

    return keywords


def should_merge_trends(trend1, trend2, threshold=0.75):
    """
    Determina si dos trends deben fusionarse basándose en múltiples criterios.

    Criterios de fusión:
    1. Similitud de texto > threshold (75%)
    2. Uno contiene al otro (normalizado)
    3. Comparten >= 70% de palabras clave significativas
    """
    title1 = trend1['title']
    title2 = trend2['title']

    norm1 = normalize_title(title1)
    norm2 = normalize_title(title2)

    # Criterio 1: Similitud alta
    similarity = similar(norm1, norm2)
    if similarity >= threshold:
        return True, similarity

    # Criterio 2: frase completa contenida, con al menos dos palabras.
    tokens1 = normalized_tokens(title1)
    tokens2 = normalized_tokens(title2)
    if tokens1 and tokens2 and (
        contains_phrase(tokens1, tokens2) or contains_phrase(tokens2, tokens1)
    ):
        shorter = min(len(tokens1), len(tokens2))
        longer = max(len(tokens1), len(tokens2))
        containment_ratio = shorter / longer

        if shorter >= 2 and containment_ratio >= 0.6:
            return True, containment_ratio

    # Criterio 3: Palabras clave compartidas
    keywords1 = extract_keywords(title1)
    keywords2 = extract_keywords(title2)

    if keywords1 and keywords2:
        shared = keywords1 & keywords2
        total = keywords1 | keywords2
        jaccard = len(shared) / len(total) if total else 0

        if jaccard >= 0.7:
            return True, jaccard

    return False, 0.0


def unify_related_trends(trends):
    """
    Unifica trends relacionados manteniendo el más relevante.

    Conserva el ID prioritario, une las fuentes y cuenta artículos únicos.
    """
    print("\n🔗 Unificando trends relacionados...")

    unified_groups = []
    processed = set()

    for i, trend1 in enumerate(trends):
        if i in processed:
            continue

        group = {
            'trends': [trend1],
            'indices': [i]
        }

        for j, trend2 in enumerate(trends[i+1:], start=i+1):
            if j in processed:
                continue

            should_merge, score = should_merge_trends(trend1, trend2)

            if should_merge:
                group['trends'].append(trend2)
                group['indices'].append(j)
                processed.add(j)
                print(f"  🔗 Fusionando: '{trend1['title'][:30]}' + '{trend2['title'][:30]}' (score: {score:.2f})")

        unified_groups.append(group)
        processed.add(i)

    unified_trends = []

    for group in unified_groups:
        group_trends = group['trends']

        if len(group_trends) == 1:
            trend = group_trends[0].copy()
            trend['title'] = TAG_DISPLAY_OVERRIDES.get(
                normalized_key(trend['title']), capitalize_title(trend['title'])
            )
            trend.setdefault('_trend_signals', sorted(trend_sources(trend)))
            unified_trends.append(trend)
        else:
            main_trend = min(group_trends, key=lambda t: t['id'])
            evidence, sources = merge_trend_evidence(group_trends)

            best_title = max(
                group_trends,
                key=lambda trend: (
                    len(extract_keywords(trend['title'])),
                    -len(trend['title']),
                ),
            )['title']

            unified_trend = main_trend.copy()
            unified_trend['title'] = TAG_DISPLAY_OVERRIDES.get(
                normalized_key(best_title), capitalize_title(best_title)
            )
            unified_trend['news_count'] = (
                len(evidence)
                if evidence
                else max((t.get('news_count', 0) for t in group_trends), default=0)
            )
            unified_trend['_article_evidence'] = evidence
            unified_trend['_trend_signals'] = sorted(sources)

            if len(sources) > 1:
                unified_trend['merged_sources'] = sorted(sources)

            unified_trends.append(unified_trend)

    print(f"✅ {len(trends)} trends → {len(unified_trends)} después de unificación")
    print(f"📊 Fusionados: {len(trends) - len(unified_trends)} grupos")

    return unified_trends


def unify_tags(tag_counter):
    """
    Unifica variantes exactas por tildes y caja.
    No fusiona por subcadena: 'Pedro' y 'Pedro Sánchez' son tags distintos.
    """
    print("\n🔗 Unificando tags similares...")

    grouped = defaultdict(Counter)
    for tag, count in tag_counter.items():
        tag_key = normalized_key(tag)
        if tag_key:
            grouped[tag_key][tag.strip()] += count

    unified = {}
    for variants in grouped.values():
        display = max(
            variants,
            key=lambda tag: (
                variants[tag],
                sum(
                    unicodedata.category(char) == 'Mn'
                    for char in unicodedata.normalize('NFD', tag)
                ),
                int(tag == capitalize_title(tag)),
                len(tag),
                tag,
            ),
        )
        tag_key = normalized_key(display)
        display = TAG_DISPLAY_OVERRIDES.get(tag_key, capitalize_title(display))
        unified[display] = sum(variants.values())

    merged_count = len(tag_counter) - len(unified)
    print(f"✅ {len(tag_counter)} variantes → {len(unified)} tags canónicos ({merged_count} fusionadas)")
    return unified


def extract_tags_as_trends(news_articles, base_id=200):
    """
    Extrae tags de las noticias y los convierte en trends.
    Cuenta cuántas noticias tiene cada tag y unifica tags similares.
    """
    print("\n🏷️ Extrayendo tags de noticias como trends...")

    tag_counter = Counter()
    evidence_by_tag = defaultdict(dict)

    for article_index, article in enumerate(news_articles):
        tags = article.get('tags', [])
        if not isinstance(tags, list):
            continue

        seen_in_article = set()
        article_tags = []
        for tag_index, tag in enumerate(tags):
            if not isinstance(tag, str) or not tag.strip():
                continue
            tag_key = normalized_key(tag)
            if not tag_key or tag_key in seen_in_article:
                continue
            seen_in_article.add(tag_key)
            article_tags.append((tag_key, tag.strip(), tag_index))

        article_tags = [
            item
            for item in article_tags
            if not any(
                is_subphrase_tag(item[0], other[0])
                for other in article_tags
                if other[0] != item[0]
            )
        ]
        for tag_key, tag, tag_index in article_tags:
            tag_counter[tag.strip()] += 1
            confidence = 1 / (1 + 0.25 * tag_index)
            evidence = article_evidence(article, article_index, confidence)
            previous = evidence_by_tag[tag_key].get(evidence['key'])
            if previous is None or evidence['confidence'] > previous['confidence']:
                evidence_by_tag[tag_key][evidence['key']] = evidence

    unified_tags = unify_tags(tag_counter)

    candidates = []
    for tag, count in unified_tags.items():
        tag_key = normalized_key(tag)
        trend = {
            'title': tag,
            'source': 'news_tags',
            'volume': f'{count} artículos',
            'timeframe': '24h noticias',
            'news_count': count,
            '_article_evidence': list(evidence_by_tag.get(tag_key, {}).values()),
            '_trend_signals': ['news_tags'],
        }
        candidates.append(trend)

    ranked_candidates = sort_trends_by_news_count(candidates, news_articles)
    tag_trends = []
    for idx, trend in enumerate(ranked_candidates[:50]):
        trend['id'] = base_id + idx
        tag_trends.append(trend)

    print(f"✅ {len(tag_trends)} tags extraídos como trends")
    return tag_trends


def count_news_by_trend(trends, news_articles):
    """
    Cuenta cuántas noticias tratan sobre cada trend.
    Compara frases completas en cada campo y prepara evidencia para el ranking.
    """
    print("\n🔍 Analizando coincidencias trends-noticias...")

    prepared_articles = []
    for article_index, article in enumerate(news_articles):
        tags = article.get('tags', [])
        if not isinstance(tags, list):
            tags = []
        subtitle = article.get('subtitle') or article.get('subtitles') or ''
        prepared_articles.append({
            'article': article,
            'index': article_index,
            'title_tokens': normalized_tokens(article.get('title', '')),
            'subtitle_tokens': normalized_tokens(subtitle),
            'body_tokens': normalized_tokens(article.get('body', '')),
            'tag_tokens': [normalized_tokens(tag) for tag in tags if isinstance(tag, str)],
        })

    for trend in trends:
        if trend.get('source') == 'news_tags':
            trend['_article_evidence'] = trend.get('_article_evidence', [])
            trend['news_count'] = len(trend['_article_evidence'])
            continue

        phrase_tokens = normalized_tokens(trend.get('title', ''))
        if not phrase_tokens:
            trend['news_count'] = 0
            trend['matched_articles'] = []
            trend['_article_evidence'] = []
            continue

        evidence = []
        matched_articles = []
        for prepared in prepared_articles:
            article = prepared['article']
            confidence = 0.0
            if contains_phrase(prepared['title_tokens'], phrase_tokens):
                confidence = 1.0
            elif any(
                contains_phrase(tag_tokens, phrase_tokens)
                for tag_tokens in prepared['tag_tokens']
            ):
                confidence = 0.95
            elif contains_phrase(prepared['subtitle_tokens'], phrase_tokens):
                confidence = 0.85
            elif contains_phrase(prepared['body_tokens'], phrase_tokens):
                confidence = 0.45

            if confidence <= 0:
                continue

            evidence.append(article_evidence(article, prepared['index'], confidence))
            matched_articles.append({
                'title': article.get('title', ''),
                'url': article.get('url', ''),
                'newspaper': article.get('newspaper', ''),
                'date': article.get('date', article.get('scraped_at', '')),
            })

        trend['_article_evidence'] = evidence
        trend['news_count'] = len(evidence)
        # Incluir lista de artículos coincidentes (máx 50 para evitar JSON enorme)
        trend['matched_articles'] = matched_articles[:50]
        if evidence:
            print(f"  🔗 '{trend['title'][:40]}': {len(evidence)} noticias")

    return trends


def merge_and_deduplicate_trends(all_trends):
    """
    Fusiona títulos normalizados sin sumar dos veces las mismas noticias.
    """
    print("\n🔄 Eliminando duplicados y fusionando trends...")

    grouped = defaultdict(list)
    for trend in all_trends:
        title_key = normalized_key(trend.get('title', ''))
        if not title_key:
            title_key = f"trend:{trend.get('id', len(grouped))}"
        grouped[title_key].append(trend)

    unique_trends = []
    for group in grouped.values():
        merged = min(group, key=lambda item: item.get('id', 0)).copy()
        evidence, sources = merge_trend_evidence(group)
        title_variants = [item.get('title', '') for item in group]
        best_title = max(
            title_variants,
            key=lambda title: (
                sum(
                    unicodedata.category(char) == 'Mn'
                    for char in unicodedata.normalize('NFD', title)
                ),
                sum(char.isupper() for char in title),
                len(title.split()),
                -len(title),
            ),
        )
        merged['title'] = TAG_DISPLAY_OVERRIDES.get(
            normalized_key(best_title), capitalize_title(best_title)
        )
        merged['news_count'] = (
            len(evidence)
            if evidence
            else max((item.get('news_count', 0) for item in group), default=0)
        )
        merged['_article_evidence'] = evidence
        merged['_trend_signals'] = sorted(sources)
        if len(sources) > 1:
            merged['merged_sources'] = sorted(sources)
        elif 'merged_sources' in merged:
            merged.pop('merged_sources')
        unique_trends.append(merged)

    print(f"✅ {len(all_trends)} trends → {len(unique_trends)} únicos")
    return unique_trends


def sort_trends_by_news_count(trends, news_articles=None):
    """
    Ordena por una puntuación explicable de cobertura, confianza, diversidad,
    actualidad y señal de Google/X. Cada componente se normaliza entre 0 y 1.
    """
    news_articles = news_articles or []
    article_total = len({article_identity(article, index) for index, article in enumerate(news_articles)})
    all_outlets = {
        str(article.get('newspaper') or '').strip().casefold()
        for article in news_articles
        if article.get('newspaper')
    }
    now = datetime.now(timezone.utc)

    for trend in trends:
        evidence_by_key = {
            item.get('key'): item
            for item in trend.get('_article_evidence', [])
            if item.get('key')
        }
        evidence = list(evidence_by_key.values())
        if evidence:
            trend['_article_evidence'] = evidence
            trend['news_count'] = len(evidence)

        prevalence = min(len(evidence) / article_total, 1.0) if article_total else 0.0
        confidence = (
            sum(item.get('confidence', 0) for item in evidence) / len(evidence)
            if evidence
            else 0.0
        )
        matched_outlets = {
            str(item.get('newspaper') or '').strip().casefold()
            for item in evidence
            if item.get('newspaper')
        }
        diversity = (
            min(len(matched_outlets) / len(all_outlets), 1.0)
            if all_outlets
            else 0.0
        )
        recency_values = []
        for item in evidence:
            value = evidence_recency(item, now)
            if value is not None:
                recency_values.append(value)
        recency = (
            sum(recency_values) / len(recency_values)
            if recency_values
            else (0.5 if evidence else 0.0)
        )
        sources = trend_sources(trend)
        google_x_signal = sum(
            source in sources for source in ('google', 'x_trends')
        ) / 2

        normalized_factors = {
            'article_prevalence': prevalence,
            'mean_confidence': confidence,
            'outlet_diversity': diversity,
            'recency': recency,
            'google_x_signal': google_x_signal,
        }
        weighted_factors = {
            name: TREND_RANK_WEIGHTS[name] * value * 100
            for name, value in normalized_factors.items()
        }
        trend['ranking_score'] = round(sum(weighted_factors.values()), 2)
        trend['ranking_factors'] = {
            name: round(value, 2) for name, value in weighted_factors.items()
        }

    return sorted(
        trends,
        key=lambda trend: (
            -trend.get('ranking_score', 0),
            -trend.get('news_count', 0),
            trend.get('id', 0),
        ),
    )


async def scrape_trends(hours):
    """Scrapea Google Trends"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        page = await context.new_page()

        url = f"https://trends.google.com/trending?geo=ES&hl=es&sort=search-volume&hours={hours}"
        await page.goto(url, wait_until='networkidle', timeout=45000)

        await page.wait_for_selector('table.enOdEe-wZVHld-zg7Cn', timeout=30000)
        await page.wait_for_selector('tr[data-row-id]', timeout=20000)

        rows = await page.query_selector_all('tr[data-row-id]')
        trends = []

        base_id = 1 if hours == '24' else 20

        for i, row in enumerate(rows[:15]):
            try:
                title_elem = await row.query_selector('div.mZ3RIc')
                title = await title_elem.inner_text() if title_elem else ''

                if not title.strip():
                    continue

                volume_elem = await row.query_selector('div.lqv0Cb, div.qNpYPd')
                volume = await volume_elem.inner_text() if volume_elem else '0'

                time_elem = await row.query_selector('div.A7jE4')
                time = await time_elem.inner_text() if time_elem else ''

                trend = {
                    'id': base_id + i,
                    'title': title.strip(),
                    'source': 'google',
                    'volume': volume.strip(),
                    'timeframe': f"{time.strip()} ({hours}h)",
                    'news_count': 0
                }
                trends.append(trend)
            except:
                continue

        await browser.close()
        print(f"Google {hours}h: {len(trends)} trends")
        return trends


async def scrape_xtrends():
    """Scrapea X Trends desde múltiples fuentes (fallback)"""
    sources = [
        ("https://trends24.in/spain/", 'h2', 'section.stat-card', scrape_trends24),
        ("https://getdaytrends.com/spain/", '[data-testid="trend"]', None, scrape_getdaytrends),
    ]

    xtrends = []
    base_id = 100

    for idx, (url, selector1, selector2, scraper) in enumerate(sources):
        try:
            print(f"🔄 Probando X Trends fuente {idx+1}: {url}")
            trends = await scraper(url, selector1, selector2, base_id + (idx * 50))
            if trends:
                print(f"✅ X Trends fuente {idx+1}: {len(trends)} trends")
                xtrends.extend(trends[:20])
                break
        except Exception as e:
            print(f"❌ X Trends fuente {idx+1} falló: {str(e)[:100]}")
            continue

    if not xtrends:
        print("⚠️ Todas las fuentes X Trends fallaron - usando fallback")
        xtrends = []

    print(f"X Trends total: {len(xtrends)}")
    return xtrends


async def scrape_trends24(url, selector1, selector2, base_id):
    """Scraping específico para trends24.in"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            viewport={'width': 1280, 'height': 720}
        )
        page = await context.new_page()

        await page.goto(url, wait_until='domcontentloaded', timeout=45000)
        await page.wait_for_selector(selector1, timeout=30000)

        trends = []
        sections = await page.query_selector_all(selector2)

        for sec_idx, section in enumerate(sections[:3]):
            try:
                list_elem = await section.query_selector('ol.stat-card-list')
                if not list_elem:
                    continue

                items = await list_elem.query_selector_all('li.stat-card-item')

                for i, item in enumerate(items[:10]):
                    try:
                        link_elem = await item.query_selector('a.trend-link')
                        title = await link_elem.inner_text() if link_elem else ''

                        if not title.strip():
                            continue

                        item_text = await item.inner_text()
                        volume = 'N/A'

                        match = re.search(r'with ([\d.]+[KMB]?) tweet', item_text, re.IGNORECASE)
                        if match:
                            volume = match.group(1) + 'M tweets'

                        timeframe = '24h trends'
                        if 'longest' in item_text.lower():
                            match_time = re.search(r'for (\d+) hrs?', item_text)
                            if match_time:
                                timeframe = f"{match_time.group(1)}h trending"

                        trend = {
                            'id': base_id + (sec_idx * 10) + i + 1,
                            'title': title.strip(),
                            'source': 'x_trends',
                            'volume': volume,
                            'timeframe': timeframe,
                            'news_count': 0
                        }
                        trends.append(trend)
                    except:
                        continue
            except:
                continue

        await browser.close()
        return trends


async def scrape_getdaytrends(url, selector1, selector2, base_id):
    """Scraping específico para getdaytrends.com"""
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            viewport={'width': 1280, 'height': 720}
        )
        page = await context.new_page()

        await page.goto(url, wait_until='domcontentloaded', timeout=45000)
        await page.wait_for_selector(selector1, timeout=30000)

        trends = []
        items = await page.query_selector_all(selector1)

        for i, item in enumerate(items[:25]):
            try:
                title_elem = await item.query_selector('div[data-testid="trend-name"]')
                title = await title_elem.inner_text() if title_elem else ''

                if not title.strip():
                    continue

                volume_elem = await item.query_selector('[data-testid="tweets"]')
                volume = await volume_elem.inner_text() if volume_elem else 'N/A'

                trend = {
                    'id': base_id + i,
                    'title': title.strip(),
                    'source': 'x_trends',
                    'volume': volume,
                    'timeframe': '24h trends',
                    'news_count': 0
                }
                trends.append(trend)
            except:
                continue

        await browser.close()
        return trends


async def main():
    print("🚀 GOOGLE TRENDS + X TRENDS + TAGS NOTICIAS ESPAÑA")

    print("🔄 Scraping Google Trends 24h...")
    google_24h = await scrape_trends('24')

    print("🔄 Scraping Google Trends 4h...")
    google_4h = await scrape_trends('4')

    print("🔄 Scraping X Trends...")
    xtrends = await scrape_xtrends()

    news_url = "https://raw.githubusercontent.com/Alfesito/ES-News-Topics/refs/heads/main/news_json/noticias_24h.json"
    news_articles = fetch_news_24h(news_url)

    tag_trends = []
    if news_articles:
        tag_trends = extract_tags_as_trends(news_articles)

    all_trends = google_24h + google_4h + xtrends + tag_trends

    # FILTRAR TÉRMINOS EXCLUIDOS
    print("\n🚫 Aplicando filtro de exclusión...")
    all_trends = filter_excluded_trends(all_trends)

    unique_trends = merge_and_deduplicate_trends(all_trends)

    if news_articles:
        unique_trends = count_news_by_trend(unique_trends, news_articles)

    unified_trends = unify_related_trends(unique_trends)

    # Ordenar por puntuación ponderada y retirar evidencia de trabajo interna.
    sorted_trends = sort_trends_by_news_count(unified_trends, news_articles)
    for trend in sorted_trends:
        trend.pop('_article_evidence', None)
        trend.pop('_trend_signals', None)

    result = {
        'timestamp': datetime.now().isoformat(),
        'summary': {
            'google_total': len(google_24h) + len(google_4h),
            'xtrends_total': len(xtrends),
            'tags_total': len(tag_trends),
            'unique_total': len(sorted_trends),
            'unified_count': len(unique_trends) - len(unified_trends),
            'with_news': sum(1 for t in sorted_trends if t.get('news_count', 0) > 0),
            'without_news': sum(1 for t in sorted_trends if t.get('news_count', 0) == 0)
        },
        'trends': sorted_trends
    }

    print(json.dumps(result, indent=2, ensure_ascii=False))

    output_dir = Path(__file__).resolve().parents[1] / 'tags_json'
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / 'trends_google&x.json'
    with output_path.open('w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print("\n✅ Guardado: trends_google&x.json")
    print(f"📊 Total: {len(sorted_trends)} trends")
    print(f"🔗 Trends unificados: {len(unique_trends) - len(unified_trends)}")
    print(f"🔝 Con noticias: {sum(1 for t in sorted_trends if t.get('news_count', 0) > 0)}")
    print(f"🏷️ Tags extraídos: {len(tag_trends)}")


if __name__ == "__main__":
    asyncio.run(main())
