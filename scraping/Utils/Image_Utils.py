from urllib.parse import urljoin, urlparse


class ImageUtils:
    @staticmethod
    def _url_desde_elemento(elemento):
        """Obtiene una URL de imagen de atributos habituales."""
        if elemento.name == 'meta':
            valor = elemento.get('content') or elemento.get('src') or ''
            return str(valor).strip()

        for atributo in (
            'data-src',
            'data-lazy-src',
            'data-original',
            'data-original-src',
            'src',
        ):
            valor = elemento.get(atributo)
            if valor:
                return str(valor).strip()

        for atributo in ('srcset', 'data-srcset', 'data-lazy-srcset'):
            valor = elemento.get(atributo)
            if valor:
                primera_candidata = str(valor).split(',')[0].strip()
                if primera_candidata:
                    return primera_candidata.split()[0].strip()

        return ''

    @staticmethod
    def _hacer_url_absoluta(soup, url):
        """Resuelve URLs relativas con la URL canónica o la etiqueta base."""
        if not url or urlparse(url).scheme:
            return url

        base = soup.find('base', href=True)
        base_url = str(base.get('href', '')).strip() if base else ''

        if not base_url:
            canonical = soup.find('link', rel='canonical', href=True)
            base_url = str(canonical.get('href', '')).strip() if canonical else ''

        if not base_url:
            og_url = soup.find('meta', property='og:url', content=True)
            base_url = str(og_url.get('content', '')).strip() if og_url else ''

        return urljoin(base_url, url) if base_url else url

    @staticmethod
    def extract_image(soup, specific_selectors=None):
        """Busca imagen principal con créditos. Fallbacks múltiples."""
        if specific_selectors:
            # Selectores específicos por periódico
            for selector in specific_selectors:
                img = soup.select_one(selector)
                if not img:
                    continue
                url = ImageUtils._url_desde_elemento(img)
                if url:
                    return {
                        'url': ImageUtils._hacer_url_absoluta(soup, url),
                        'credits': '',
                    }

        # Fallbacks universales de metadatos y enlaces de imagen.
        meta_image = (
            soup.find('meta', property='og:image', content=True)
            or soup.find('meta', property='og:image:url', content=True)
            or soup.find('meta', property='og:image:secure_url', content=True)
            or soup.find('meta', attrs={'name': 'twitter:image'}, content=True)
            or soup.find('meta', attrs={'name': 'twitter:image:src'}, content=True)
            or soup.find('meta', attrs={'name': 'twitter:image:url'}, content=True)
            or soup.find('meta', attrs={'name': 'image'}, content=True)
            or soup.find('meta', attrs={'itemprop': 'image'}, content=True)
            or soup.find('link', attrs={'rel': 'image_src'}, href=True)
        )
        if meta_image:
            atributo = 'href' if meta_image.name == 'link' else 'content'
            url = str(meta_image.get(atributo, '')).strip()
            if url:
                return {
                    'url': ImageUtils._hacer_url_absoluta(soup, url),
                    'credits': '',
                }

        return {'url': '', 'credits': ''}

    @staticmethod
    def format_credits(*parts):
        """Combina partes relacionadas con la imagen (credits, alt, description) en un único string limpio.

        - Elimina entradas vacías y las repite en orden de aparición.
        - Usa ' — ' como separador.
        """
        seen = set()
        out = []
        for p in parts:
            if not p:
                continue
            s = str(p).strip()
            if not s:
                continue
            if s in seen:
                continue
            seen.add(s)
            out.append(s)
        return ' — '.join(out)