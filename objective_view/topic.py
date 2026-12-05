"""Modelo de contexto para un tema que se va a analizar con IA."""

from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional


@dataclass
class Topic:
    """Agrupa la selección y el resultado de un análisis temático.

    El modelo mantiene separadas las entradas del análisis (título, tags y
    artículos) del prompt y del resultado generado por el proveedor de IA.
    """

    title: str
    tags: List[str] = field(default_factory=list)
    articles: List[Dict] = field(default_factory=list)
    prompt: str = ""
    result: Optional[Dict] = None

    @classmethod
    def from_selection(
        cls,
        title: str,
        tags: List[str],
        articles: List[Dict],
    ) -> "Topic":
        return cls(
            title=(title or "").strip(),
            tags=list(tags or []),
            articles=list(articles or []),
        )

    @property
    def sources(self) -> List[str]:
        return sorted(
            {
                article.get("newspaper", "").strip()
                for article in self.articles
                if isinstance(article, dict)
                and isinstance(article.get("newspaper"), str)
                and article.get("newspaper", "").strip()
            }
        )

    def with_prompt(self, prompt: str) -> "Topic":
        return replace(self, prompt=prompt)

    def with_result(self, result: Dict) -> "Topic":
        return replace(self, result=result)

    def to_context(self) -> Dict:
        """Devuelve el contexto serializable mínimo para una IA o auditoría."""
        context = {
            "title": self.title,
            "tags": list(self.tags),
            "article_count": len(self.articles),
            "sources": self.sources,
            "articles": [
                {
                    "index": index,
                    "newspaper": article.get("newspaper", ""),
                    "date": article.get("date", ""),
                    "title": article.get("title", ""),
                    "subtitle": article.get("subtitle", ""),
                    "url": article.get("url", ""),
                    "body": article.get("body") or article.get("content", ""),
                }
                for index, article in enumerate(self.articles, start=1)
                if isinstance(article, dict)
            ],
        }
        if self.prompt:
            context["prompt"] = self.prompt
        if self.result is not None:
            context["result"] = self.result
        return context

    def to_provider_inputs(self):
        """Mantiene compatible la firma actual de los proveedores."""
        return self.articles, self.title, self.tags
