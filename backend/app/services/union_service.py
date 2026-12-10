"""Union Education & Legal Explanation module (spec section 8)."""
from app.services.types import RoutedQuestion

UNION_TOPICS = [
    {
        "id": "history",
        "title_sw": "Historia ya Tanganyika na Zanzibar",
        "title_en": "History of Tanganyika and Zanzibar",
        "question_sw": "Historia ya Tanganyika na Zanzibar kabla ya Muungano ni ipi?",
        "question_en": "What is the history of Tanganyika and Zanzibar before the Union?",
    },
    {
        "id": "formation",
        "title_sw": "Kuundwa kwa Muungano na Hati za Muungano",
        "title_en": "Formation of the Union and the Articles of Union",
        "question_sw": "Muungano ulianzaje na Hati za Muungano zinasema nini?",
        "question_en": "How was the Union formed and what do the Articles of Union say?",
    },
    {
        "id": "structure",
        "title_sw": "Muundo wa Jamhuri ya Muungano",
        "title_en": "Structure of the United Republic",
        "question_sw": "Muundo wa Jamhuri ya Muungano wa Tanzania ukoje?",
        "question_en": "What is the structure of the United Republic of Tanzania?",
    },
    {
        "id": "union_matters",
        "title_sw": "Mambo ya Muungano",
        "title_en": "Union Matters",
        "question_sw": "Mambo ya Muungano ni yapi?",
        "question_en": "Which matters are Union matters?",
    },
    {
        "id": "non_union_matters",
        "title_sw": "Mambo yasiyo ya Muungano",
        "title_en": "Non-Union Matters",
        "question_sw": "Mambo yasiyo ya Muungano ni yapi?",
        "question_en": "Which matters are not Union matters?",
    },
    {
        "id": "governments",
        "title_sw": "Serikali ya Muungano na Serikali ya Mapinduzi ya Zanzibar",
        "title_en": "The Union Government and the Revolutionary Government of Zanzibar",
        "question_sw": "Serikali ya Zanzibar inahusika na nini?",
        "question_en": "What is the Zanzibar Government responsible for?",
    },
    {
        "id": "institutions",
        "title_sw": "Mamlaka na uhusiano wa taasisi za Muungano na Zanzibar",
        "title_en": "Powers and relations between Union and Zanzibar institutions",
        "question_sw": "Taasisi za Muungano na za Zanzibar zinahusianaje?",
        "question_en": "How do the Union and Zanzibar institutions relate?",
    },
    {
        "id": "constitutions",
        "title_sw": "Katiba ya Jamhuri ya Muungano na Katiba ya Zanzibar",
        "title_en": "The Union Constitution and the Zanzibar Constitution",
        "question_sw": "Katiba ya Muungano na Katiba ya Zanzibar zinahusianaje?",
        "question_en": "How do the Union Constitution and the Zanzibar Constitution relate?",
    },
    {
        "id": "models",
        "title_sw": "Muundo wa sasa na miundo inayopendekezwa",
        "title_en": "Current structure versus proposed constitutional models",
        "question_sw": "Tofauti kati ya muundo wa sasa wa Muungano na muundo uliopendekezwa ni ipi?",
        "question_en": "What is the difference between the current Union structure and the proposed model?",
    },
]


class UnionService:
    def topics(self) -> list[dict]:
        return UNION_TOPICS

    def extra_instructions(self, routed: RoutedQuestion, language: str) -> str:
        if routed.union_mode == "historical":
            return (
                "This is a HISTORICAL Union question. Describe history from the documents and say clearly that you are "
                "describing history. Where CURRENT sources are also provided, label them as the position in force today."
            )
        return (
            "This is a CURRENT Union question. Describe the constitutional position in force from the CURRENT sources. "
            "Mention history only if a HISTORICAL source is provided and label it as history."
        )
