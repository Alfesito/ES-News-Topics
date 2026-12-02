#!/usr/bin/env python3
"""
Analizador de Relaciones entre Tags de Noticias
Construye un grafo de co-ocurrencias basado en tags que aparecen juntos
"""


import json
import re
import requests
from collections import defaultdict, Counter
from itertools import combinations
from pathlib import Path
import unicodedata



def normalize_tag(tag):
    """
    Normaliza un tag para comparar variantes de mayúsculas, tildes y espacios.
    """
    if not isinstance(tag, str):
        return ''
    text = unicodedata.normalize('NFKD', tag)
    text = ''.join(char for char in text if unicodedata.category(char) != 'Mn')
    tokens = re.findall(r'\w+', text.casefold())
    if tokens == ['eeuu']:
        tokens = ['ee', 'uu']
    return ' '.join(tokens)



TAG_DISPLAY_OVERRIDES = {
    'ee uu': 'EE. UU.', 'erc': 'ERC', 'ia': 'IA', 'onu': 'ONU',
    'otan': 'OTAN', 'pce': 'PCE', 'pib': 'PIB', 'pnv': 'PNV',
    'pp': 'PP', 'psoe': 'PSOE', 'ue': 'UE', 'vox': 'Vox',
}


def is_subphrase(short_tag, long_tag):
    short_tokens = tuple(short_tag.split())
    long_tokens = tuple(long_tag.split())
    return (
        len(short_tokens) < len(long_tokens)
        and any(
            long_tokens[index:index + len(short_tokens)] == short_tokens
            for index in range(len(long_tokens) - len(short_tokens) + 1)
        )
    )


def capitalize_tag(tag):
    """
    Capitaliza correctamente un tag.
    """
    tag_key = normalize_tag(tag)
    if tag_key in TAG_DISPLAY_OVERRIDES:
        return TAG_DISPLAY_OVERRIDES[tag_key]

    lowercase_words = {'de', 'del', 'la', 'el', 'los', 'las', 'y', 'en', 'un', 'una', 
                       'con', 'por', 'para', 'al', 'a', 'o', 'u', 'e', "-", "vs", "vs."}


    words = tag.split()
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



def fetch_news(url):
    """
    Descarga el JSON de noticias desde la URL.
    """
    try:
        print(f"📰 Descargando noticias desde: {url}")
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        news_data = response.json()
        print(f"✅ {len(news_data)} noticias cargadas")
        return news_data
    except Exception as e:
        print(f"❌ Error descargando noticias: {str(e)}")
        return []



def build_tag_graph(news_articles):
    """
    Construye un grafo de relaciones entre tags.


    Retorna:
    - tag_relations: dict con tags como keys y set de tags relacionados como values
    - tag_stats: dict con estadísticas por tag (frecuencia, co-ocurrencias)
    """
    print("\n🔗 Construyendo grafo de relaciones entre tags...")


    min_relation_support = 2
    display_frequency = defaultdict(Counter)
    tag_frequency = Counter()
    cooccurrence_count = Counter()

    processed_articles = 0
    for article in news_articles:
        tags = article.get('tags', [])
        if not isinstance(tags, list):
            continue

        unique_tags = set()
        article_displays = defaultdict(set)
        for tag in tags:
            if not isinstance(tag, str) or not tag.strip():
                continue
            norm_tag = normalize_tag(tag)
            if not norm_tag:
                continue
            unique_tags.add(norm_tag)
            article_displays[norm_tag].add(capitalize_tag(tag.strip()))

        # Si el mismo artículo trae un tag y su frase extendida, conserva la frase.
        unique_tags = {
            tag
            for tag in unique_tags
            if not any(is_subphrase(tag, longer_tag) for longer_tag in unique_tags if longer_tag != tag)
        }

        if not unique_tags:
            continue
        processed_articles += 1

        # Frecuencia por artículo, no por repeticiones del mismo tag.
        for norm_tag in sorted(unique_tags):
            tag_frequency[norm_tag] += 1
            for display in article_displays[norm_tag]:
                display_frequency[norm_tag][display] += 1

        for tag1, tag2 in combinations(sorted(unique_tags), 2):
            cooccurrence_count[(tag1, tag2)] += 1

    def display_quality(tag):
        decomposed = unicodedata.normalize('NFD', tag)
        accents = sum(unicodedata.category(char) == 'Mn' for char in decomposed)
        return accents, int(tag == capitalize_tag(tag)), sum(char.isupper() for char in tag)

    tag_canonical = {}
    for norm_tag, variants in display_frequency.items():
        tag_canonical[norm_tag] = max(
            variants,
            key=lambda variant: (variants[variant], *display_quality(variant), variant),
        )

    tag_relations = {tag: set() for tag in tag_frequency}
    for pair, support in cooccurrence_count.items():
        if support < min_relation_support:
            continue
        tag1, tag2 = pair
        tag_relations[tag1].add(tag2)
        tag_relations[tag2].add(tag1)

    relation_count = sum(len(relations) for relations in tag_relations.values()) // 2
    print(f"✅ {len(tag_relations)} tags únicos encontrados")
    print(f"📊 {processed_articles} noticias con tags procesadas")
    print(f"🔗 {relation_count} relaciones con soporte de al menos {min_relation_support} noticias")

    tag_stats = {}
    for norm_tag in sorted(tag_relations):
        related_tags = tag_relations[norm_tag]
        related_with_strength = []
        for related_tag in related_tags:
            pair = tuple(sorted((norm_tag, related_tag)))
            support = cooccurrence_count[pair]
            union = tag_frequency[norm_tag] + tag_frequency[related_tag] - support
            jaccard = support / union if union else 0
            related_with_strength.append({
                'tag': tag_canonical[related_tag],
                'cooccurrence_count': support,
                'association_score': round(jaccard, 4),
            })

        related_with_strength.sort(
            key=lambda item: (
                -item['association_score'],
                -item['cooccurrence_count'],
                normalize_tag(item['tag']),
            )
        )
        tag_stats[tag_canonical[norm_tag]] = {
            'frequency': tag_frequency[norm_tag],
            'related_count': len(related_tags),
            'related_tags': [item['tag'] for item in related_with_strength],
            'related_scores': related_with_strength,
        }

    return tag_relations, tag_stats, tag_canonical



def find_tag_clusters(tag_relations, tag_canonical, min_cluster_size=3):
    """
    Encuentra componentes conectados de tags relacionados mediante DFS iterativa.

    Usa una pila explícita para evitar RecursionError en grafos grandes.
    """
    print("\n🎯 Identificando clusters de tags relacionados...")

    visited = set()
    clusters = []

    # Encontrar todos los componentes conectados sin recursión.
    for start_tag in tag_relations:
        if start_tag in visited:
            continue

<<<<<<< HEAD
    # Búsqueda iterativa para evitar límites de recursión en grafos grandes.
    for tag in tag_relations.keys():
        if tag not in visited:
            cluster = set()
            pending = [tag]
            visited.add(tag)
            while pending:
                current = pending.pop()
                cluster.add(current)
                for related_tag in tag_relations.get(current, set()):
                    if related_tag not in visited:
                        visited.add(related_tag)
                        pending.append(related_tag)
            if len(cluster) >= min_cluster_size:
                clusters.append(cluster)


    # Convertir a formato legible con tags capitalizados
=======
        cluster = set()
        stack = [start_tag]
        visited.add(start_tag)

        while stack:
            tag = stack.pop()
            cluster.add(tag)

            for related_tag in tag_relations.get(tag, set()):
                if related_tag not in visited:
                    # Marcar al añadirlo a la pila para no insertarlo varias veces.
                    visited.add(related_tag)
                    stack.append(related_tag)

        if len(cluster) >= min_cluster_size:
            clusters.append(cluster)

    # Convertir a formato legible con tags capitalizados.
>>>>>>> e08f7e26e24b5e4fa73ce39d184c298c0717a9c4
    clusters_formatted = []
    for cluster in sorted(clusters, key=len, reverse=True):
        cluster_tags = sorted(tag_canonical[tag] for tag in cluster)
        clusters_formatted.append({
            'size': len(cluster_tags),
            'tags': cluster_tags
        })

    print(f"✅ {len(clusters_formatted)} clusters identificados")
    return clusters_formatted


def analyze_tag_network(news_url):
    """
    Función principal que analiza la red de tags.
    """
    # Descargar noticias
    news_articles = fetch_news(news_url)


    if not news_articles:
        print("❌ No se pudieron cargar las noticias")
        return


    # Construir grafo de relaciones
    tag_relations, tag_stats, tag_canonical = build_tag_graph(news_articles)


    # Encontrar clusters
    clusters = find_tag_clusters(tag_relations, tag_canonical)


    # Preparar resultado (SIN transitive_relations)
    result = {
        'metadata': {
            'total_tags': len(tag_relations),
            'total_articles': len(news_articles),
            'total_relations': sum(len(relations) for relations in tag_relations.values()) // 2,
            'total_clusters': len(clusters)
        },
        'tag_stats': tag_stats,
        'clusters': clusters,
        'direct_relations': {
            tag_canonical[tag]: tag_stats[tag_canonical[tag]]['related_tags']
            for tag, relations in sorted(
                tag_relations.items(),
                key=lambda item: (-len(item[1]), normalize_tag(tag_canonical[item[0]])),
            )
        }
    }


    # Crear la carpeta de salida aunque el checkout no contenga JSON de tags.
    output_dir = Path(__file__).resolve().parent / 'tags_json'
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / 'tag_relations.json'
    with output_path.open('w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)


    print("\n✅ Resultados guardados en: tag_relations.json")
    print(f"📊 Estructura del JSON:")
    print(f"   - metadata: información general")
    print(f"   - tag_stats: estadísticas de {len(tag_stats)} tags")
    print(f"   - clusters: {len(clusters)} grupos identificados")
    print(f"   - direct_relations: relaciones directas entre tags")


    return result



def query_tag_relations(tag_name, relation_file='tag_relations.json'):
    """
    Consulta las relaciones de un tag específico.
    """
    try:
        with open(relation_file, 'r', encoding='utf-8') as f:
            data = json.load(f)


        # Buscar el tag (normalizado)
        tag_normalized = normalize_tag(tag_name)


        # Buscar coincidencia
        matched_tag = None
        for tag in data['tag_stats'].keys():
            if normalize_tag(tag) == tag_normalized:
                matched_tag = tag
                break


        if not matched_tag:
            print(f"❌ Tag '{tag_name}' no encontrado")
            return


        stats = data['tag_stats'][matched_tag]


        print(f"\n📌 Tag: {matched_tag}")
        print(f"🔢 Frecuencia: {stats['frequency']} apariciones")
        print(f"🔗 Relaciones directas: {stats['related_count']}")
        print(f"\n🔝 Top 10 tags más relacionados:")
        for i, related_tag in enumerate(stats['related_tags'][:10], 1):
            print(f"   {i}. {related_tag}")
        
        # Buscar cluster al que pertenece
        for cluster in data['clusters']:
            if matched_tag in cluster['tags']:
                print(f"\n🎯 Pertenece a un cluster de {cluster['size']} tags:")
                print(f"   {', '.join(cluster['tags'][:15])}")
                if len(cluster['tags']) > 15:
                    print(f"   ... y {len(cluster['tags']) - 15} más")
                break


    except FileNotFoundError:
        print(f"❌ Archivo '{relation_file}' no encontrado. Ejecuta primero el análisis.")
    except Exception as e:
        print(f"❌ Error: {str(e)}")



if __name__ == "__main__":
    import sys

    # URL del JSON de noticias
    NEWS_URL = "https://raw.githubusercontent.com/Alfesito/ES-News-Topics/refs/heads/main/news_json/noticias_24h.json"

    # Si se pasa un argumento, consultar ese tag
    if len(sys.argv) > 1:
        tag_name = ' '.join(sys.argv[1:])
        query_tag_relations(tag_name, './tags_json/tag_relations.json')
    else:
        # Modo análisis completo
        print("🚀 ANALIZADOR DE RELACIONES ENTRE TAGS")
        analyze_tag_network(NEWS_URL)
        print("\n💡 Usa: python script.py \"nombre_tag\" para consultar relaciones de un tag específico")
