from scraping.Scraper.Base_Scraper import NewsScraperBase
from urllib.parse import urljoin
import re


class LaVanguardiaScraper(NewsScraperBase):
    def __init__(self):
        super().__init__('lavanguardia.com')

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

            # autor en card
            list_author = ''
            auth_card = article.select_one('.author, .byline, .nota__autor, .autor')
            if auth_card:
                list_author = self.text.cleantext(auth_card)

            time_tag = article.find('time')
            date_raw = time_tag.get('datetime') if time_tag else ''
            datetimestr = self.date.normalizedatetime(date_raw)

            try:
                details = self.scrape_article_details(link)
                final_title = details.get('title', title) or title
                final_author = details.get('author', list_author) or list_author

                articleid = self.idgen.generate_id_from_url(link) if link else self.idgen.generateshortid('LaVanguardia', datetimestr, final_title)

                ordered = self.article.create_ordered_article(
                    'La Vanguardia', articleid, datetimestr, details.get('tags', []),
                    final_title, details.get('subtitle', ''), link, final_author,
                    details.get('image', {'url': '', 'credits': ''}),
                    details.get('body', '')
                )
                results.append(ordered)
            except Exception as error:
                print(f"⚠️ La Vanguardia: artículo omitido por un error ({type(error).__name__}): {link} ({error})")
        return results[:25]

    def _scrape_article_details(self, soup):
        # TITLE
        title_elem = soup.find('h1')
        title = self.text.cleantext(title_elem) if title_elem else ''

        # SUBTITLE / bajada
        subtitle_elem = (
            soup.select_one('p.lead') or
            soup.select_one('.lead') or
            soup.select_one('.subtitle') or
            soup.select_one('.subtitulo') or
            soup.select_one('.bajada') or
            soup.select_one('.summary') or
            soup.select_one('.deck') or
            soup.select_one('.standfirst') or
            soup.select_one('.article-subtitle') or
            soup.select_one('.article-subtitulo') or
            soup.select_one('.article__subtitle') or
            soup.select_one('.bc-acciona__lead') or
            soup.select_one('.supra-title') or
            soup.select_one('h2.subtitulo') or
            soup.select_one('h2.subtitle') or
            soup.select_one('h2.lead')
        )
        subtitle = self.text.cleantext(subtitle_elem) if subtitle_elem else ''

        # AUTHOR: clases habituales y meta[name=author]
        author = ''
        auth = soup.select_one('a[rel="author"], .author_name, .byline a, .byline, .autor, .nota__autor a, .author')
        if auth:
            author = self.text.cleantext(auth)
        else:
            meta_author = soup.find('meta', attrs={'name': 'author'})
            if meta_author:
                author = meta_author.get('content', '').strip()

        # TAGS - Estructura específica de La Vanguardia
        tags = []
        # Buscar el contenedor de tags
        tags_container = False
        #tags_container = soup.find('div', class_='tags-container')
        if tags_container:
            # Buscar todos los enlaces con clase 'tag-name'
            tag_links = tags_container.find_all('a', class_='tag-name')
            for a in tag_links:
                tag_text = a.get_text(' ', strip=False)
                if tag_text:
                    tags.append(tag_text)
        
        # Fallback: meta tags
        if not tags:
            meta_tags = soup.find_all('meta', attrs={'property': 'article:tag'})
            tags = [t.get('content', '') for t in meta_tags if t.get('content')]

        # BODY: contenedor principal actual `.article_story`, con respaldos.
        candidatos_cuerpo = [
            soup.find('div', class_='article_story'),
            soup.find('div', class_='article-modules'),
            soup.find('div', itemprop='articleBody'),
            soup.find('div', class_=re.compile(r'(article-modules|article-body|cuerpo|content|entry|contenido)')),
            soup.find('article'),
            soup.find('main'),
        ]
        body_container = next(
            (contenedor for contenedor in candidatos_cuerpo if contenedor and contenedor.find('p')),
            soup.find('article') or soup.find('main'),
        )
        paragraphs = []
        if body_container:
            # Priorizar párrafos con clase 'paragraph'; si no hay, tomar cualquier <p>.
            paragraphs = body_container.find_all('p', class_=re.compile(r'paragraph')) or body_container.find_all('p')
        else:
            paragraphs = soup.find_all('p')

        body_parts = []
        for p in paragraphs:
            t = self.text.cleantext(p)
            if not t:
                continue
            low = t.lower()
            if 'publicidad' in low or 'anuncio' in low:
                continue
            body_parts.append(t)
        body = ' '.join(body_parts)

        # Las etiquetas originales se entregan sin procesar.

        # IMAGE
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
