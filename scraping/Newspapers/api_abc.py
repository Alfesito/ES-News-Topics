import re
from scraping.Scraper.Base_Scraper import NewsScraperBase
from urllib.parse import urljoin


class ABCScraper(NewsScraperBase):
    def __init__(self):
        super().__init__('abc.es')
    
    def _scrape_list_articles(self, soup, base_url):
        results = []
        articles = soup.find_all('article')[:25]
        for article in articles:
            h2tag = article.find('h2')
            if not h2tag:
                continue
            atag = h2tag.find('a')
            if not atag:
                continue

            title = self.text.cleantext(atag.get('title') or atag.text)
            if not title:
                continue

            link = atag.get('href', '')
            if link.startswith('/'):
                link = urljoin('https://www.abc.es', link)
            elif not link.startswith('http'):
                continue

            authortag = (
                article.select_one('p.v-op span.v-op__t a')
                or article.find('span', class_='voc-onplus__author')
            )
            listauthor = self.text.cleantext(authortag) if authortag else 'Redacción'

            timetag = article.find('time')
            dateraw = timetag.get('datetime') if timetag else None
            datetimestr = self.date.normalizedatetime(dateraw)

            details = self.scrape_article_details(link)
            finaltitle = details.get('title', title) or title
            finalauthor = details.get('author') or listauthor

            articleid = (
                self.idgen.generate_id_from_url(link)
                if link
                else self.idgen.generateshortid('ABC', datetimestr, finaltitle)
            )

            orderedarticle = self.article.create_ordered_article(
                'abc.es', articleid, datetimestr, details.get('tags', []),
                finaltitle, details.get('subtitle', ''), link,
                finalauthor, details.get('image', {'url': '', 'credits': ''}),
                details.get('body', '')
            )
            results.append(orderedarticle)
        return results[:25]
    
    def _scrape_article_details(self, soup):
        # TÍTULO
        title_elem = soup.find('h1')
        title = self.text.cleantext(title_elem) if title_elem else ''

        # SUBTÍTULO
        subtitle_elem = (
            soup.select_one('h1 + h2.v-a-s-t')
            or soup.select_one('.v-a-s-t')
            or soup.find(class_='voc-subtitle')
        )
        subtitle = self.text.cleantext(subtitle_elem) if subtitle_elem else ''

        # AUTOR: los metadatos del artículo son más fiables que `p.v-op`,
        # que también se reutiliza para firmas, notas relacionadas o créditos.
        author = ''
        for atributos in (
            {'name': 'author'},
            {'property': 'article:author'},
            {'name': 'dc.creator'},
        ):
            meta_author = soup.find('meta', attrs=atributos)
            if meta_author and meta_author.get('content'):
                valor = str(meta_author.get('content'))
                if not valor.startswith(('http://', 'https://')):
                    author = self.text.cleantext(valor)
                    break

        if not author:
            authorsection = soup.find('section', class_='voc-author')
            if authorsection:
                authorlink = authorsection.select_one('p.voc-author__name a')
                author = self.text.cleantext(authorlink) if authorlink else ''
        if not author:
            authortag = soup.select_one('p.v-op span.v-op__t a')
            author = self.text.cleantext(authortag) if authortag else ''

        # TAGS: `article:tag` marca etiquetas; no se sustituyen por secciones.
        tags = []
        article_tags = soup.find('meta', attrs={'property': 'article:tag'})
        if article_tags and article_tags.get('content'):
            tags = re.split(r',\s*', str(article_tags.get('content')))
        else:
            tag_container = soup.select_one('ul.tags, ul.etiquetas, .tags, .etiquetas')
            if tag_container:
                tags = [
                    a.get_text(' ', strip=False)
                    for a in tag_container.find_all('a')
                ]

        # CUERPO
        bodyparagraphs = soup.find_all('p', class_='v-d-p')[:12]
        if not bodyparagraphs:
            bodyparagraphs = soup.find_all('p', class_='voc-p')[:12]
        body_parts = []
        for p in bodyparagraphs:
            ptext = self.text.cleantext(p)
            if len(ptext) > 30:
                body_parts.append(ptext)
        body = ' '.join(body_parts)[:3000]

        # Las etiquetas originales se entregan sin procesar.

        # IMAGE
        image = self.image.extract_image(soup, [
            'figure.voc-img-figure img.voc-img[src]',
            'img.voc-img[src]',
            'figure.v-a-img-c img.v-a-img[src]',
            'img.v-a-img[src]',
            'meta[property="og:image"]'
        ])

        # Completar credits
        if not image.get('credits'):
            caption_text = ''
            caption_author = ''
            fig = soup.find('figure', class_='voc-img-figure')
            figcap = None
            if fig:
                figcap = fig.find_next_sibling('figcaption') or fig.find('figcaption')
            if not figcap:
                figcap = soup.find('figcaption', class_='voc-figcaption-container')

            if figcap:
                text_span = figcap.find('span', class_='voc-figcaption--text')
                author_span = figcap.find('span', class_='voc-figcaption--author')
                if text_span:
                    caption_text = self.text.cleantext(text_span)
                if author_span:
                    caption_author = self.text.cleantext(author_span)

            if not caption_text:
                img_elem = soup.select_one('figure.voc-img-figure img.voc-img') or soup.select_one('img.voc-img')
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
