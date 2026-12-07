from scraping.Scraper.Base_Scraper import NewsScraperBase
from urllib.parse import urljoin
import re

class ElEspanolScraper(NewsScraperBase):
    def __init__(self):
        super().__init__('elespanol.com')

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
            link = a_tag.get('href', '')
            if link.startswith('/'):
                link = urljoin('https://www.elespanol.com', link)
            elif not link.startswith('http'):
                continue

            # fecha
            time_tag = article.find('time')
            date_raw = time_tag.get('datetime') if time_tag else ''
            datetimestr = self.date.normalizedatetime(date_raw)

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
        return results

    def _scrape_article_details(self, soup):
        # TITLE
        title_elem = soup.find(['h1', 'h2'])
        title = self.text.cleantext(title_elem) if title_elem else ''

        # SUBTITLE
        subtitle_elem = (soup.select_one('p.subtitulo') or soup.select_one('p.lead') or soup.find('h2'))
        subtitle = self.text.cleantext(subtitle_elem) if subtitle_elem else ''

        # AUTHOR
        author = ''
        auth = soup.select_one('a[rel="author"], .author, .autor, .byline')
        if auth:
            author = self.text.cleantext(auth)
        else:
            meta_author = soup.find('meta', attrs={'name': 'author'})
            if meta_author:
                author = meta_author.get('content', '').strip()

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
            paragraphs = soup.find_all('p')[:30]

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
            if len(t) < 30:
                continue
            body_parts.append(t)
        body = ' '.join(body_parts)[:5000]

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
                    author = fig.select_one('.article-media__caption-author')
                    provider = fig.select_one('.article-media__caption-provider')
                    caption_text = self.text.cleantext(description) if description else ''
                    caption_author = self.text.cleantext(author) if author else ''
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
