from scraping.Scraper.Base_Scraper import NewsScraperBase
from urllib.parse import urljoin
import json
import re


def _nombres_autor_json_ld(valor):
    """Extrae nombres explícitos de autor de un valor JSON-LD."""
    if isinstance(valor, str):
        return [valor.strip()] if valor.strip() else []
    if isinstance(valor, dict):
        nombre = valor.get('name') or valor.get('author') or valor.get('creator')
        return _nombres_autor_json_ld(nombre)
    if isinstance(valor, list):
        nombres = []
        for elemento in valor:
            nombres.extend(_nombres_autor_json_ld(elemento))
        return nombres
    return []


def _autor_json_ld(soup):
    """Obtiene autor real de metadatos JSON-LD, si existe."""
    for script in soup.find_all('script', type='application/ld+json'):
        try:
            datos = json.loads(script.string or script.get_text() or '')
        except (json.JSONDecodeError, TypeError):
            continue

        cola = [datos]
        while cola:
            elemento = cola.pop(0)
            if isinstance(elemento, list):
                cola.extend(elemento)
                continue
            if not isinstance(elemento, dict):
                continue

            nombres = _nombres_autor_json_ld(elemento.get('author'))
            if not nombres:
                nombres = _nombres_autor_json_ld(elemento.get('creator'))
            if nombres:
                return ', '.join(nombres)

            grafo = elemento.get('@graph')
            if isinstance(grafo, list):
                cola.extend(grafo)

    return ''


class ElEspanolScraper(NewsScraperBase):
    def __init__(self):
        super().__init__('El Español')

    def _scrape_list_articles(self, soup, base_url):
        results = []
        main = soup.find('main') or soup
        articles = main.find_all('article')[:25]
        for article in articles:
            # título y enlace
            title_tag = article.find(['h2', 'h3', 'h1'])
            a_tag = title_tag.find('a') if title_tag else article.find('a')
            if not a_tag:
                continue
            title = self.text.cleantext(a_tag.get('title') or a_tag.text)
            if not title or len(title) < 8:
                continue
            enlace = (a_tag.get('href') or '').strip()
            if not enlace or enlace.startswith(("#", "javascript:", "mailto:")):
                continue
            link = urljoin(base_url, enlace)
            if not link.startswith(('http://', 'https://')):
                continue

            # fecha
            time_tag = article.find('time')
            date_raw = time_tag.get('datetime') if time_tag else ''
            datetimestr = self.date.normalizedatetime(date_raw)

            try:
                details = self.scrape_article_details(link)
                final_title = details.get('title', title) or title

                articleid = self.idgen.generate_id_from_url(link) if link else self.idgen.generateshortid('ElEspanol', datetimestr, final_title)

                ordered = self.article.create_ordered_article(
                    'El Español', articleid, datetimestr, details.get('tags', []),
                    final_title, details.get('subtitle', ''), link, details.get('author', ''),
                    details.get('image', {'url': '', 'credits': ''}),
                    details.get('body', '')
                )
                results.append(ordered)
            except Exception as error:
                print(f"⚠️ El Español: artículo omitido por un error ({type(error).__name__}): {link} ({error})")
        return results

    def _scrape_article_details(self, soup):
        # TITLE
        title_elem = soup.find(['h1', 'h2'])
        title = self.text.cleantext(title_elem) if title_elem else ''

        # SUBTITLE / bajada
        subtitle_elem = (
            soup.select_one('p.subtitulo') or
            soup.select_one('p.lead') or
            soup.select_one('.subtitle') or
            soup.select_one('.subtitulo') or
            soup.select_one('.bajada') or
            soup.select_one('.lead') or
            soup.select_one('.standfirst') or
            soup.select_one('.summary') or
            soup.select_one('.deck') or
            soup.select_one('.main__apertura-subtitle') or
            soup.select_one('.main__apertura-subtext') or
            soup.select_one('h2.subtitle') or
            soup.select_one('h2.subtitulo') or
            soup.find('h2')
        )
        subtitle = self.text.cleantext(subtitle_elem) if subtitle_elem else ''

        # AUTHOR
        author = ''
        auth = (
            soup.select_one('a[rel="author"]') or
            soup.select_one('.data-name a') or
            soup.select_one('.data-name') or
            soup.select_one('.art__author') or
            soup.select_one('.author_name') or
            soup.select_one('.author-name') or
            soup.select_one('.article-author') or
            soup.select_one('.article__author') or
            soup.select_one('.byline') or
            soup.select_one('.autor') or
            soup.select_one('.author')
        )
        if auth:
            author = self.text.cleantext(auth)
        else:
            meta_author = soup.find('meta', attrs={'name': 'author'})
            if meta_author:
                author = meta_author.get('content', '').strip()
            if not author:
                author = _autor_json_ld(soup)

        # Limpiar el author si contiene "Publicada" o "Publicado"
        if author:
            if ' Publicada' in author:
                author = author.split(' Publicada')[0].strip()
            elif ' Publicado' in author:
                author = author.split(' Publicado')[0].strip()

        # TAGS
        tags = []
        tag_container = soup.select_one('.tags, .etiquetas, ul.tags')
        if tag_container:
            tags = [a.get_text(' ', strip=False) for a in tag_container.find_all('a')]
        else:
            meta_tags = soup.find_all('meta', attrs={'property': 'article:tag'})
            tags = [t.get('content', '') for t in meta_tags if t.get('content')]

        # BODY: preferir el contenedor real del artículo sobre navegación y publicidad.
        body_container = (
            soup.select_one('.article-body__content')
            or soup.select_one('.article-body__container')
            or soup.find('div', class_=re.compile(r'(article-body|contenido|cuerpo|article-content|article__body)'))
            or soup.find('article')
            or soup.find('main')
        )
        if body_container:
            paragraphs = body_container.find_all('p')
        else:
            paragraphs = soup.find_all('p')

        body_parts = []
        for p in paragraphs:
            if p.find_parent(class_='article-media'):
                continue
            if p.find_parent(class_='article-media__caption'):
                continue
            if p.find_parent(class_='container--widgets'):
                continue
            if p.find_parent('figure'):
                continue

            t = self.text.cleantext(p)
            if not t:
                continue
            low = t.lower()
            if 'publicidad' in low or 'anuncio' in low:
                continue
            body_parts.append(t)
        body = ' '.join(body_parts)

        # Las etiquetas originales se entregan sin procesar.

        # IMAGE: imagen principal de El Español, sin confundirla con fotos de autor.
        image = self.image.extract_image(soup, [
            '.article-media img',
            '.article-media picture source',
            'img[src].foto, img[src].imagen',
            'meta[property="og:image"]',
            'meta[name="twitter:image"]',
        ])

        if not image.get('credits'):
            caption_text = ''
            caption_author = ''
            caption_provider = ''
            fig = soup.select_one('.article-media')

            if fig:
                if fig.select_one('img, picture'):
                    description = fig.select_one('.article-media__caption-description')
                    imagen_autora = fig.select_one('.article-media__caption-author')
                    provider = fig.select_one('.article-media__caption-provider')
                    caption_text = self.text.cleantext(description) if description else ''
                    caption_author = self.text.cleantext(imagen_autora) if imagen_autora else ''
                    caption_provider = self.text.cleantext(provider) if provider else ''

            if not fig:
                fig = soup.select_one('figure:not(.art__media--author)')
                figcap = None
                if fig:
                    figcap = fig.find('figcaption') or fig.find_next_sibling('figcaption')
                if not figcap:
                    figcap = soup.select_one('figure:not(.art__media--author) figcaption')

                if figcap:
                    txt = figcap.get_text(separator=' ').strip()
                    if '—' in txt:
                        parts = [p.strip() for p in txt.split('—', 1)]
                        caption_text = parts[0]
                        caption_author = parts[1] if len(parts) > 1 else ''
                    else:
                        caption_text = txt
                        sp = figcap.select_one('.autor, .author')
                        if sp:
                            caption_author = self.text.cleantext(sp)

            if not any((caption_text, caption_author, caption_provider)) and fig:
                img_elem = fig.select_one('img')
                if img_elem:
                    caption_text = (img_elem.get('alt') or '').strip()

            image['credits'] = self.image.format_credits(
                caption_text, caption_author, caption_provider
            )

        return {
            'title': title,
            'subtitle': subtitle,
            'author': author,
            'tags': tags,
            'body': body,
            'image': image
        }
