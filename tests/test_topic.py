import unittest

from objective_view.topic import Topic


class TopicTests(unittest.TestCase):
    def test_builds_serializable_context_with_sources(self):
        topic = Topic.from_selection(
            "Caso de ejemplo",
            ["ONU", "Pedro Sánchez"],
            [
                {
                    "newspaper": "ABC",
                    "title": "Primera noticia",
                    "subtitle": "Resumen",
                    "body": "Cuerpo",
                    "url": "https://example.test/1",
                },
                {
                    "newspaper": "El País",
                    "title": "Segunda noticia",
                    "content": "Contenido legado",
                    "url": "https://example.test/2",
                },
            ],
        )

        context = topic.to_context()

        self.assertEqual(topic.title, "Caso de ejemplo")
        self.assertEqual(topic.sources, ["ABC", "El País"])
        self.assertEqual(context["article_count"], 2)
        self.assertEqual(context["articles"][0]["body"], "Cuerpo")
        self.assertEqual(context["articles"][1]["body"], "Contenido legado")

    def test_result_and_prompt_are_immutable_transitions(self):
        topic = Topic.from_selection("Tema", [], [])
        prepared = topic.with_prompt("Analiza el tema")
        completed = prepared.with_result({"resumen": "Resultado"})

        self.assertEqual(topic.prompt, "")
        self.assertIsNone(topic.result)
        self.assertEqual(prepared.prompt, "Analiza el tema")
        self.assertIsNone(prepared.result)
        self.assertEqual(completed.result["resumen"], "Resultado")
        self.assertEqual(
            completed.to_context()["prompt"],
            "Analiza el tema",
        )
        self.assertEqual(
            completed.to_context()["result"]["resumen"],
            "Resultado",
        )

    def test_provider_inputs_keep_current_provider_contract(self):
        topic = Topic.from_selection("Tema", ["Tag"], [{"title": "Noticia"}])

        articles, title, tags = topic.to_provider_inputs()

        self.assertEqual(title, "Tema")
        self.assertEqual(tags, ["Tag"])
        self.assertEqual(len(articles), 1)


if __name__ == "__main__":
    unittest.main()
