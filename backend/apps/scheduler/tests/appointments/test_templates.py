import pytest

from apps.core.exceptions import BusinessRuleViolation
from apps.scheduler.services.templates import (
    CHECKLIST_TEMPLATES,
    DEFAULT_CHECKLIST_TEMPLATES,
    TEMPLATE_CHOICES,
    TEMPLATES,
    get_template_checklist_items,
    get_template_events,
)


@pytest.mark.django_db
class TestGetTemplateEvents:
    """Testes para a função de obtenção de templates de cronograma."""

    def test_get_religious_12m_template(self) -> None:
        """Retorna eventos do template religious_12m com estrutura correta."""
        events = get_template_events("religious_12m")

        assert len(events) == 10
        for event in events:
            assert "title" in event
            assert "event_type" in event
            assert "offset_days" in event
            assert isinstance(event["offset_days"], int)

    def test_get_beach_6m_template(self) -> None:
        """Retorna eventos do template beach_6m."""
        events = get_template_events("beach_6m")

        assert len(events) == 8
        assert events[0]["title"] == "Definir local na praia"

    def test_get_civil_buffet_3m_template(self) -> None:
        """Retorna eventos do template civil_buffet_3m."""
        events = get_template_events("civil_buffet_3m")

        assert len(events) == 7

    def test_invalid_template_raises_business_rule_violation(self) -> None:
        """Template inexistente levanta BusinessRuleViolation."""
        with pytest.raises(BusinessRuleViolation) as exc_info:
            get_template_events("invalid_template_name")

        assert exc_info.value.code == "template_not_found"
        assert "invalid_template_name" in str(exc_info.value.detail)

    def test_all_template_names_are_valid(self) -> None:
        """Todos os nomes em TEMPLATE_CHOICES são válidos."""
        for name in TEMPLATE_CHOICES:
            events = get_template_events(name)
            assert isinstance(events, list)
            assert len(events) > 0

    def test_templates_are_not_mutated_on_access(self) -> None:
        """get_template_events não modifica a estrutura original do template."""
        events = get_template_events("religious_12m")

        assert "offset_days" in events[0], (
            "Após o acesso, offset_days deve permanecer no dict original"
        )

        # O template no registry deve permanecer intacto
        original = TEMPLATES["religious_12m"]
        assert "offset_days" in original[0]

    def test_empty_template_name_raises(self) -> None:
        """Nome vazio ou nulo levanta erro apropriado."""
        with pytest.raises(BusinessRuleViolation):
            get_template_events("")


@pytest.mark.django_db
class TestGetTemplateChecklistItems:
    """Testes para obtenção de itens iniciais de checklist por template."""

    def test_get_default_checklist_when_none_or_empty(self) -> None:
        """Quando template é None ou vazio, retorna cópia do checklist padrão."""
        from_none = get_template_checklist_items(None)
        from_empty = get_template_checklist_items("")

        assert len(from_none) == len(DEFAULT_CHECKLIST_TEMPLATES)
        assert from_none == from_empty
        from_none[0]["title"] = "Mutado"
        assert DEFAULT_CHECKLIST_TEMPLATES[0]["title"] != "Mutado"

    @pytest.mark.parametrize("template_name", TEMPLATE_CHOICES)
    def test_get_checklist_for_registered_templates(self, template_name: str) -> None:
        """Cada template canônico possui checklist próprio e imutável."""
        items = get_template_checklist_items(template_name)

        assert len(items) == len(CHECKLIST_TEMPLATES[template_name])
        for item in items:
            assert "title" in item
            assert "description" in item
            assert "priority" in item
            assert isinstance(item["offset_days"], int)

        original_title = CHECKLIST_TEMPLATES[template_name][0]["title"]
        items[0]["title"] = "Alterado em memória"
        assert CHECKLIST_TEMPLATES[template_name][0]["title"] == original_title

    def test_invalid_template_raises_template_not_found(self) -> None:
        """Template desconhecido lança BusinessRuleViolation('template_not_found')."""
        with pytest.raises(BusinessRuleViolation) as exc_info:
            get_template_checklist_items("inexistente")

        assert exc_info.value.code == "template_not_found"
