from scraping.Scraper.Base_Scraper import NewsScraperBase
from urllib.parse import urljoin
import re

class LaVozDeGaliciaScraper(NewsScraperBase):
    def __init__(self):
        super().__init__('La Voz De Galicia')

    def _scrape_list_articles(self, soup, base_url):
        results = []
        main = soup.find('main') or soup
        articles = main.find_all('article')[:25]
        for article in articles:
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

            list_author = ''
            auth_card = article.select_one('.author, .autor, .byline, .nota__autor')
            if auth_card:
                list_author = self.text.cleantext(auth_card)

            time_tag = article.find('time')
            date_raw = time_tag.get('datetime') if time_tag else ''
            datetimestr = self.date.normalizedatetime(date_raw)

            try:
                details = self.scrape_article_details(link)
                final_title = details.get('title', title) or title
                final_author = details.get('author', list_author) or list_author

                articleid = self.idgen.generate_id_from_url(link) if link else self.idgen.generateshortid('LaVozDeGalicia', datetimestr, final_title)

                ordered = self.article.create_ordered_article(
                    'La Voz De Galicia', articleid, datetimestr, details.get('tags', []),
                    final_title, details.get('subtitle', ''), link, final_author,
                    details.get('image', {'url': '', 'credits': ''}),
                    details.get('body', '')
                )
                results.append(ordered)
            except Exception as error:
                print(f"⚠️ La Voz De Galicia: artículo omitido por un error ({type(error).__name__}): {link} ({error})")
        return results[:25]

    def _scrape_article_details(self, soup):
        # TITLE
        title_elem = soup.find(['h1', 'h2'])
        title = self.text.cleantext(title_elem) if title_elem else ''

        # SUBTITLE / bajada
        subtitle_elem = (
            soup.select_one('.subtitle.t-bld') or
            soup.select_one('.subtitle') or
            soup.select_one('.subtitulo') or
            soup.select_one('.bajada') or
            soup.select_one('p.lead') or
            soup.select_one('.lead') or
            soup.select_one('h3.subtitle') or
            soup.select_one('h2.subtitle') or
            soup.select_one('h2.subtitulo')
        )
        subtitle = self.text.cleantext(subtitle_elem) if subtitle_elem else ''

        # AUTHOR
        author = ''
        auth = (
            soup.select_one('a[rel="author"]') or
            soup.select_one('.a-min-author') or
            soup.select_one('.author_name') or
            soup.select_one('.autor') or
            soup.select_one('.byline') or
            soup.select_one('.firma a') or
            soup.select_one('.author')
        )
        if auth:
            author = self.text.cleantext(auth)
        else:
            meta_author = soup.find('meta', attrs={'name': 'author'})
            if meta_author:
                author = meta_author.get('content', '').strip()

        # TAGS
        tags = []
        tag_container = soup.select_one('.tags, .etiquetas, ul.tags')
        if tag_container:
            tags = [a.get_text(' ', strip=False) for a in tag_container.find_all('a')]
        else:
            meta_tags = soup.find_all('meta', attrs={'property': 'article:tag'})
            tags = [t.get('content', '') for t in meta_tags if t.get('content')]

        # BODY: contenedor principal `article.root`, con respaldos robustos.
        candidatos_cuerpo = [
            soup.select_one('article.root.container'),
            soup.select_one('article.root'),
            soup.find('div', class_=re.compile(r'(article-body|article__body|cuerpo|articulo|content|article-body__content|articleText)')),
            soup.find('article'),
            soup.find('main'),
        ]
        body_container = next(
            (contenedor for contenedor in candidatos_cuerpo if contenedor and contenedor.find('p')),
            soup.find('article') or soup.find('main'),
        )
        paragraphs = []
        if body_container:
            # Priorizar párrafos con clase o role específica y luego cualquier <p>.
            paragraphs = body_container.find_all('p', class_=re.compile(r'(txt|paragraph|texto|article-paragraph)')) or body_container.find_all('p')
        else:
            paragraphs = soup.find_all('p')

        body_parts = []
        for p in paragraphs:
            t = self.text.cleantext(p)
            if not t:
                continue
            low = t.lower()
            # Evitar avisos breves de publicidad o anuncios; no filtrar párrafos largos.
            if (len(t) < 40) and ('publicidad' in low or 'anuncio' in low):
                continue
            body_parts.append(t)
        body = ' '.join(body_parts)

        # Las etiquetas originales se entregan sin procesar.

        # IMAGE: usar helper y completar credits
        image = self.image.extract_image(soup, [
            'figure img[src]', 'img[src].imagen, img[src].foto', 'meta[property="og:image"]'
        ])
        if not image.get('credits'):
            caption_text = ''
            caption_author = ''
            fig = soup.find('figure')
            figcap = None
            if fig:
                figcap = fig.find('figcaption') or fig.find_next_sibling('figcaption')
            if not figcap:
                figcap = soup.select_one('figcaption')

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

            if not caption_text:
                img_elem = soup.select_one('figure img') or soup.select_one('img')
                if img_elem:
                    caption_text = (img_elem.get('alt') or '').strip()

            image['credits'] = self.image.format_credits(caption_text, caption_author)

        return {
            'title': title,
            'subtitle': subtitle,
            'author': author,
            'tags': tags,
            'body': body,
            'image': image
        }
