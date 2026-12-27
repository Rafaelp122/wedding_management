from decimal import Decimal
from typing import Any, cast, no_type_check
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.contracts.models import Contract
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
    ObjectNotFoundError,
)
from apps.finances.models import Expense
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
)
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.logistics.interfaces import create_item_for_contract
from apps.logistics.models import Item
from apps.logistics.schemas import ItemIn, ItemPatchIn
from apps.logistics.services.item_service import ItemService
from apps.logistics.tests.factories import ContractFactory as _ContractFactory
from apps.logistics.tests.factories import ItemFactory as _ItemFactory
from apps.suppliers.models import Supplier
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def ItemFactory(*args: Any, **kwargs: Any) -> Item:
    return cast(Item, _ItemFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def _setup_item_context(user: User) -> tuple[Wedding, Contract]:
    """Helper: cria wedding + contract no contexto do user."""
    wedding = WeddingFactory(user_context=user)
    supplier = SupplierFactory(company=user.company)
    contract = ContractFactory(wedding=wedding, supplier=supplier)
    return wedding, contract


@pytest.mark.django_db
class TestItemServiceCreate:
    """Testes de criação de itens via ItemService."""

    def test_create_item_with_contract(self, user: Any) -> None:
        """Criação de item vinculado a contrato — wedding deriva do contrato."""
        wedding, contract = _setup_item_context(user)

        data: dict[str, Any] = {
            "contract": contract.uuid,
            "name": "Buquê de Rosas",
            "quantity": 5,
        }

        with tenant_context(user.company):
            item = ItemService.create(ItemIn(**data))

        assert item.company_id == user.company.id
        assert item.contract == contract
        assert item.wedding == wedding
        assert item.name == "Buquê de Rosas"
        assert item.quantity == 5
        assert item.acquisition_status == Item.AcquisitionStatus.PENDING

    def test_create_item_with_explicit_wedding_no_contract(self, user: Any) -> None:
        """Item pode ser criado sem contrato, com wedding explícito."""
        wedding, _ = _setup_item_context(user)

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "name": "Item avulso",
            "quantity": 1,
        }

        with tenant_context(user.company):
            item = ItemService.create(ItemIn(**data))

        assert item.company_id == user.company.id
        assert item.wedding == wedding
        assert item.contract is None

    def test_create_item_with_contract_instance(self, user: Any) -> None:
        """create() aceita contrato via UUID."""
        _, contract = _setup_item_context(user)

        data: dict[str, Any] = {
            "contract": contract.uuid,
            "name": "Cadeiras",
            "quantity": 100,
        }

        with tenant_context(user.company):
            item = ItemService.create(ItemIn(**data))
        assert item.contract == contract

    def test_create_item_contract_not_found(self, user: Any) -> None:
        """UUID de contrato inexistente levanta ObjectNotFoundError."""
        data: dict[str, Any] = {
            "contract": uuid4(),
            "name": "Fantasma",
            "quantity": 1,
        }

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.create(ItemIn(**data))

        assert "contract_not_found_or_denied" in str(exc_info.value.code)

    def test_create_item_multitenancy_contract(self) -> None:
        """Usuário A não pode criar item com contrato do Usuário B."""
        user_a = UserFactory()
        user_b = UserFactory()
        _, contract_b = _setup_item_context(user_b)

        data: dict[str, Any] = {
            "contract": contract_b.uuid,
            "name": "Invasão",
            "quantity": 1,
        }

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.create(ItemIn(**data))

        assert "contract_not_found_or_denied" in str(exc_info.value.code)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_create_item_fail_closed_outside_context(self, user: Any) -> None:
        """Fora de tenant_context, create() falha ruidosamente."""
        wedding, _ = _setup_item_context(user)
        with pytest.raises(TenantContextMissingError):
            ItemService.create(ItemIn(wedding=wedding.uuid, name="Sem Contexto"))

    @no_type_check
    def test_create_item_rejects_contract_instance_from_other_tenant(self) -> None:
        """Instância de Contract pré-carregada também passa por validação tenant."""
        user_a = UserFactory()
        user_b = UserFactory()
        _, contract_b = _setup_item_context(user_b)
        payload = ItemIn.model_construct(
            wedding=None,
            contract=contract_b,
            name="Invasão por instância",
            description="",
            quantity=1,
            acquisition_status="PENDING",
        )

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.create(payload)

        assert exc_info.value.code == "contract_not_found_or_denied"

    def test_create_item_without_contract_and_wedding_raises_error(
        self, user: Any
    ) -> None:
        """
        Sem contrato E sem wedding, create() levanta BusinessRuleViolation
        em vez de IntegrityError obscuro do banco.
        """
        data: dict[str, Any] = {
            "name": "Item solto no vácuo",
            "quantity": 1,
        }

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.create(ItemIn(**data))

        assert "item_missing_wedding" in str(exc_info.value.code)

    def test_create_item_mismatched_wedding_and_contract(self, user: Any) -> None:
        """
        Se contract e wedding são fornecidos e divergem,
        levanta DomainIntegrityError.
        """
        _, contract_a = _setup_item_context(user)
        wedding_b = WeddingFactory(user_context=user)

        data: dict[str, Any] = {
            "contract": contract_a.uuid,
            "wedding": wedding_b.uuid,
            "name": "Item conflitante",
            "quantity": 1,
        }

        with tenant_context(user.company):
            with pytest.raises(DomainIntegrityError) as exc_info:
                ItemService.create(ItemIn(**data))

        assert "item_contract_wedding_mismatch" in str(exc_info.value.code)

    def test_create_item_matching_wedding_and_contract(self, user: Any) -> None:
        """
        Se contract e wedding são fornecidos e coincidem,
        cria o item com sucesso.
        """
        wedding, contract = _setup_item_context(user)

        data: dict[str, Any] = {
            "contract": contract.uuid,
            "wedding": wedding.uuid,
            "name": "Item consistente",
            "quantity": 1,
        }

        with tenant_context(user.company):
            item = ItemService.create(ItemIn(**data))
        assert item.contract == contract
        assert item.wedding == wedding

    def test_create_item_with_wedding_instance(self, user: Any) -> None:
        """Criação de item passando wedding por UUID."""
        wedding, _ = _setup_item_context(user)

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "name": "Item com instância",
            "quantity": 1,
        }

        with tenant_context(user.company):
            item = ItemService.create(ItemIn(**data))
        assert item.wedding == wedding

    def test_create_item_with_nonexistent_wedding_uuid_raises_error(
        self, user: Any
    ) -> None:
        """
        Criação de item com UUID de casamento inexistente
        levanta ObjectNotFoundError.
        """
        data: dict[str, Any] = {
            "wedding": uuid4(),
            "name": "Item fantasma",
            "quantity": 1,
        }

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.create(ItemIn(**data))

        assert "wedding_not_found_or_denied" in str(exc_info.value.code)

    def test_create_item_for_contract_interface(self, user: Any) -> None:
        """Interface create_item_for_contract cria item usando tenant_context ativo."""
        wedding, contract = _setup_item_context(user)

        with tenant_context(user.company):
            item = create_item_for_contract(
                payload={"name": "Mesa Posta", "quantity": 12},
                contract_uuid=contract.uuid,
            )

        assert item.company_id == user.company.id
        assert item.contract == contract
        assert item.wedding == wedding
        assert item.name == "Mesa Posta"
        assert item.quantity == 12

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_create_item_for_contract_interface_fail_closed(self, user: Any) -> None:
        """Interface create_item_for_contract falha fora de tenant_context."""
        _, contract = _setup_item_context(user)

        with pytest.raises(TenantContextMissingError):
            create_item_for_contract(
                payload={"name": "Mesa Posta", "quantity": 12},
                contract_uuid=contract.uuid,
            )


@pytest.mark.django_db
class TestItemServiceUpdate:
    """Testes de atualização de itens via ItemService."""

    def test_update_item_name(self, user: Any) -> None:
        """Atualização de campos simples é permitida."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding, name="Velho")

        with tenant_context(user.company):
            updated = ItemService.update(
                item, ItemPatchIn.model_construct(name="Novo Nome")
            )

        assert updated.name == "Novo Nome"

    def test_update_item_acquisition_status(self, user: Any) -> None:
        """Troca de status de aquisição é permitida (BR-L04)."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with tenant_context(user.company):
            updated = ItemService.update(
                item,
                ItemPatchIn.model_construct(
                    acquisition_status=Item.AcquisitionStatus.IN_PROGRESS
                ),
            )

        assert updated.acquisition_status == Item.AcquisitionStatus.IN_PROGRESS

    def test_update_item_cannot_change_wedding(self, user: Any) -> None:
        """Wedding é bloqueado no update."""
        wedding1, contract = _setup_item_context(user)
        wedding2 = WeddingFactory(user_context=user)
        item = ItemFactory(contract=contract, wedding=wedding1)

        with tenant_context(user.company):
            updated = ItemService.update(
                item, ItemPatchIn.model_construct(wedding=wedding2.uuid)
            )

        assert updated.wedding == wedding1

    def test_update_item_cross_tenant(self, user: Any) -> None:
        """Item de outro tenant não pode ser atualizado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_supplier = SupplierFactory(company=other_user.company)
        other_contract = ContractFactory(wedding=other_wedding, supplier=other_supplier)
        other_item = ItemFactory(contract=other_contract, wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.update(
                    other_item,
                    ItemPatchIn.model_construct(name="Hack"),
                )

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_update_item_fail_closed_outside_context(self, user: Any) -> None:
        """Atualização fora de tenant_context levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            ItemService.update(item, ItemPatchIn.model_construct(name="Sem Contexto"))

    def test_update_item_clear_contract(self, user: Any) -> None:
        """Item pode ser desvinculado do contrato (contract=None)."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with tenant_context(user.company):
            updated = ItemService.update(
                item, ItemPatchIn.model_construct(contract=None)
            )

        assert updated.contract is None

    def test_update_item_contract_matching_wedding(self, user: Any) -> None:
        """Atualização do contrato para um contrato com casamento correspondente."""
        wedding, contract1 = _setup_item_context(user)
        supplier = SupplierFactory(company=user.company)
        contract2 = ContractFactory(wedding=wedding, supplier=supplier)
        item = ItemFactory(contract=contract1, wedding=wedding)

        with tenant_context(user.company):
            updated = ItemService.update(
                item,
                ItemPatchIn.model_construct(contract=contract2.uuid),
            )

        assert updated.contract == contract2

    def test_update_item_contract_mismatched_wedding_raises_error(
        self, user: Any
    ) -> None:
        """Atualização do contrato para um com casamento diferente levanta erro."""
        wedding1, contract1 = _setup_item_context(user)
        wedding2 = WeddingFactory(user_context=user)
        supplier = SupplierFactory(company=user.company)
        contract2 = ContractFactory(wedding=wedding2, supplier=supplier)
        item = ItemFactory(contract=contract1, wedding=wedding1)

        with tenant_context(user.company):
            with pytest.raises(DomainIntegrityError) as exc_info:
                ItemService.update(
                    item,
                    ItemPatchIn.model_construct(contract=contract2.uuid),
                )

        assert "item_contract_wedding_mismatch" in str(exc_info.value.code)

    def test_update_item_persists_with_update_fields(
        self, user: Any, mocker: Any
    ) -> None:
        """update() persiste alterações com update_fields contendo updated_at."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding, name="Nome Antigo")
        spy_save = mocker.spy(item, "save")

        with tenant_context(user.company):
            ItemService.update(
                item,
                ItemPatchIn.model_construct(name="Nome Novo", quantity=10),
            )

        assert spy_save.call_count == 1
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        update_fields = set(kwargs["update_fields"])
        assert update_fields == {"name", "quantity", "updated_at"}

    def test_update_item_detach_contract(self, user: Any) -> None:
        """update() com contract=None desvincula contrato com detach_contract()."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)
        assert item.contract == contract

        with tenant_context(user.company):
            updated = ItemService.update(
                item,
                ItemPatchIn.model_construct(contract=None),
            )
        assert updated.contract is None


@pytest.mark.django_db
class TestItemServiceDelete:
    """Testes de deleção de itens via ItemService."""

    def test_delete_item_success(self, user: Any) -> None:
        """Deleção de item sem dependências é permitida."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with tenant_context(user.company):
            ItemService.delete(item)
            assert Item.objects.filter(uuid=item.uuid).count() == 0

    def test_delete_item_cross_tenant(self, user: Any) -> None:
        """Item de outro tenant não pode ser deletado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_supplier = SupplierFactory(company=other_user.company)
        other_contract = ContractFactory(wedding=other_wedding, supplier=other_supplier)
        other_item = ItemFactory(contract=other_contract, wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.delete(instance=other_item)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_delete_item_fail_closed_outside_context(self, user: Any) -> None:
        """Deleção fora de tenant_context levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            ItemService.delete(item)


@pytest.mark.django_db
class TestItemServiceTransitionStatus:
    """Testes da máquina de estados de itens."""

    def test_pending_to_in_progress(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        with tenant_context(user.company):
            result = ItemService.transition_status(item, "IN_PROGRESS")
        assert result.acquisition_status == "IN_PROGRESS"

    def test_in_progress_to_done(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        with tenant_context(user.company):
            result = ItemService.transition_status(item, "DONE")
        assert result.acquisition_status == "DONE"

    def test_in_progress_to_pending(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        with tenant_context(user.company):
            result = ItemService.transition_status(item, "PENDING")
        assert result.acquisition_status == "PENDING"

    def test_done_to_in_progress(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="DONE"
        )
        with tenant_context(user.company):
            result = ItemService.transition_status(item, "IN_PROGRESS")
        assert result.acquisition_status == "IN_PROGRESS"

    def test_pending_to_done_invalid(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation):
                ItemService.transition_status(item, "DONE")

    def test_done_to_pending_invalid(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="DONE"
        )
        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation):
                ItemService.transition_status(item, "PENDING")

    def test_transition_status_multitenancy(self, user: Any) -> None:
        """Transição com tenant diferente deve falhar."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        other_user = UserFactory()

        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.transition_status(item, "IN_PROGRESS")


@pytest.mark.django_db
class TestItemServiceSemanticLifecycle:
    """Testes dos métodos semânticos de ciclo de vida de itens."""

    def test_start_success(self, user: Any, mocker: Any) -> None:
        """start transita de PENDING para IN_PROGRESS e persiste update_fields."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        spy_save = mocker.spy(item, "save")

        with tenant_context(user.company):
            result = ItemService.start(item)

        assert result.acquisition_status == Item.AcquisitionStatus.IN_PROGRESS
        assert spy_save.call_count == 1
        _, kwargs = spy_save.call_args
        assert set(kwargs["update_fields"]) == {"acquisition_status", "updated_at"}

    def test_start_cross_tenant(self, user: Any) -> None:
        """start para item de outro tenant levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        other_user = UserFactory()
        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.start(item)

    def test_complete_success(self, user: Any, mocker: Any) -> None:
        """complete transita de IN_PROGRESS para DONE e persiste update_fields."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        spy_save = mocker.spy(item, "save")

        with tenant_context(user.company):
            result = ItemService.complete(item)

        assert result.acquisition_status == Item.AcquisitionStatus.DONE
        assert spy_save.call_count == 1
        _, kwargs = spy_save.call_args
        assert set(kwargs["update_fields"]) == {"acquisition_status", "updated_at"}

    def test_complete_invalid_transition(self, user: Any) -> None:
        """complete a partir de PENDING levanta BusinessRuleViolation."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="PENDING"
        )
        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.complete(item)
        assert exc_info.value.code == "item_invalid_status_transition"

    def test_complete_cross_tenant(self, user: Any) -> None:
        """complete para item de outro tenant levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        other_user = UserFactory()
        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.complete(item)

    def test_reopen_success(self, user: Any, mocker: Any) -> None:
        """reopen transita de DONE para IN_PROGRESS e persiste update_fields."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="DONE"
        )
        spy_save = mocker.spy(item, "save")

        with tenant_context(user.company):
            result = ItemService.reopen(item)

        assert result.acquisition_status == Item.AcquisitionStatus.IN_PROGRESS
        assert spy_save.call_count == 1
        _, kwargs = spy_save.call_args
        assert set(kwargs["update_fields"]) == {"acquisition_status", "updated_at"}

    def test_reopen_cross_tenant(self, user: Any) -> None:
        """reopen para item de outro tenant levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="DONE"
        )
        other_user = UserFactory()
        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.reopen(item)

    def test_revert_to_pending_success(self, user: Any, mocker: Any) -> None:
        """revert_to_pending transita para PENDING e persiste update_fields."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        spy_save = mocker.spy(item, "save")

        with tenant_context(user.company):
            result = ItemService.revert_to_pending(item)

        assert result.acquisition_status == Item.AcquisitionStatus.PENDING
        assert spy_save.call_count == 1
        _, kwargs = spy_save.call_args
        assert set(kwargs["update_fields"]) == {"acquisition_status", "updated_at"}

    def test_revert_to_pending_invalid_transition(self, user: Any) -> None:
        """revert_to_pending a partir de DONE levanta BusinessRuleViolation."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="DONE"
        )
        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.revert_to_pending(item)
        assert exc_info.value.code == "item_invalid_status_transition"

    def test_revert_to_pending_cross_tenant(self, user: Any) -> None:
        """revert_to_pending para item de outro tenant levanta ObjectNotFoundError."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            contract=contract, wedding=wedding, acquisition_status="IN_PROGRESS"
        )
        other_user = UserFactory()
        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                ItemService.revert_to_pending(item)

    def test_discard_and_include_success(self, user: Any) -> None:
        """discard e include alteram scope_status dentro do tenant ativo."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with tenant_context(user.company):
            discarded = ItemService.discard(item, "Substituído")
            assert discarded.scope_status == Item.ScopeStatus.DISCARDED
            assert discarded.rejection_reason == "Substituído"

            included = ItemService.include(discarded)
            assert included.scope_status == Item.ScopeStatus.INCLUDED
            assert included.rejection_reason == ""

    def test_deliver_and_mark_returned_success(self, user: Any) -> None:
        """deliver e mark_returned atualizam delivery_status dentro do tenant ativo."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(contract=contract, wedding=wedding)

        with tenant_context(user.company):
            delivered = ItemService.deliver(item)
            assert delivered.delivery_status == Item.DeliveryStatus.DELIVERED

            returned = ItemService.mark_returned(delivered)
            assert returned.delivery_status == Item.DeliveryStatus.RETURNED


@pytest.mark.django_db
class TestItemServiceLinkExistingToContract:
    """Testes de vínculo em lote de itens existentes a um contrato."""

    def test_link_existing_success_and_deduplicates(self, user: Any) -> None:
        """Vincula itens sem contrato deduplicando UUIDs repetidos."""
        wedding, contract = _setup_item_context(user)
        item_a = ItemFactory(wedding=wedding, contract=None, name="Cadeiras")
        item_b = ItemFactory(wedding=wedding, contract=None, name="Toalhas")

        with tenant_context(user.company):
            linked = ItemService.link_existing_to_contract(
                item_uuids=[item_a.uuid, item_b.uuid, item_a.uuid],
                contract_uuid=contract.uuid,
            )

        assert [item.uuid for item in linked] == [item_a.uuid, item_b.uuid]
        item_a.refresh_from_db()
        item_b.refresh_from_db()
        assert item_a.contract_id == contract.pk
        assert item_b.contract_id == contract.pk

    def test_link_existing_empty_list_returns_empty(self, user: Any) -> None:
        """Lista vazia retorna imediatamente sem consultar contratos."""
        _, contract = _setup_item_context(user)

        with tenant_context(user.company):
            linked = ItemService.link_existing_to_contract(
                item_uuids=[],
                contract_uuid=contract.uuid,
            )

        assert linked == []

    def test_link_existing_same_contract_is_idempotent(self, user: Any) -> None:
        """Re-vincular item já associado ao mesmo contrato não gera erro."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(wedding=wedding, contract=contract)

        with tenant_context(user.company):
            linked = ItemService.link_existing_to_contract(
                item_uuids=[item.uuid],
                contract_uuid=contract.uuid,
            )

        assert len(linked) == 1
        assert linked[0].contract_id == contract.pk

    def test_link_existing_rejects_discarded_item(self, user: Any) -> None:
        """Itens descartados do escopo não podem ser vinculados a contrato."""
        wedding, contract = _setup_item_context(user)
        item = ItemFactory(
            wedding=wedding,
            contract=None,
            scope_status=Item.ScopeStatus.DISCARDED,
            rejection_reason="Fora do orçamento",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.link_existing_to_contract(
                    item_uuids=[item.uuid],
                    contract_uuid=contract.uuid,
                )

        assert exc_info.value.code == "supply_item_discarded"

    def test_link_existing_rejects_item_linked_to_other_contract(
        self, user: Any
    ) -> None:
        """Item já vinculado a outro contrato falha com item_already_linked."""
        wedding, contract_a = _setup_item_context(user)
        contract_b = ContractFactory(wedding=wedding, supplier=contract_a.supplier)
        item = ItemFactory(wedding=wedding, contract=contract_a)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.link_existing_to_contract(
                    item_uuids=[item.uuid],
                    contract_uuid=contract_b.uuid,
                )

        assert exc_info.value.code == "item_already_linked"

    def test_link_existing_rejects_different_wedding(self, user: Any) -> None:
        """Item de outro casamento do mesmo tenant falha com DomainIntegrityError."""
        _, contract = _setup_item_context(user)
        other_wedding = WeddingFactory(user_context=user)
        item = ItemFactory(wedding=other_wedding, contract=None)

        with tenant_context(user.company):
            with pytest.raises(DomainIntegrityError) as exc_info:
                ItemService.link_existing_to_contract(
                    item_uuids=[item.uuid],
                    contract_uuid=contract.uuid,
                )

        assert exc_info.value.code == "item_contract_wedding_mismatch"

    def test_link_existing_cross_tenant_raises_not_found(self, user: Any) -> None:
        """Item de outro tenant levanta ObjectNotFoundError."""
        _, contract = _setup_item_context(user)
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_item = ItemFactory(wedding=other_wedding, contract=None)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.link_existing_to_contract(
                    item_uuids=[other_item.uuid],
                    contract_uuid=contract.uuid,
                )

        assert exc_info.value.code == "item_not_found_or_denied"

    def test_link_existing_rejects_expense_linked_and_clears_supplier(
        self, user: Any
    ) -> None:
        """Rejeita item já ligado a despesa avulsa e limpa supplier ao vincular contrato."""
        wedding, contract = _setup_item_context(user)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        direct_supplier = SupplierFactory(company=user.company)
        expense_item = ItemFactory(
            wedding=wedding, contract=None, expense=expense, name="Velas"
        )
        unlinked_with_supplier = ItemFactory(
            wedding=wedding,
            contract=None,
            expense=None,
            supplier=direct_supplier,
            name="Cadeiras",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.link_existing_to_contract(
                    item_uuids=[expense_item.uuid],
                    contract_uuid=contract.uuid,
                )
            assert exc_info.value.code == "item_already_linked_to_expense"

            ItemService.link_existing_to_contract(
                item_uuids=[unlinked_with_supplier.uuid],
                contract_uuid=contract.uuid,
            )

        unlinked_with_supplier.refresh_from_db()
        assert unlinked_with_supplier.contract_id == contract.pk
        assert unlinked_with_supplier.supplier_id is None


@pytest.mark.django_db
class TestItemServiceExpenseSupplierAndPrice:
    """Testes de criação e atualização com despesa avulsa, fornecedor e preço estimado."""

    def test_create_with_expense_supplier_and_estimated_price(self, user: Any) -> None:
        """Deriva wedding da despesa e persiste fornecedor e preço estimado."""
        wedding, _ = _setup_item_context(user)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        supplier = SupplierFactory(company=user.company)

        with tenant_context(user.company):
            item = ItemService.create(
                ItemIn(
                    expense=expense.uuid,
                    supplier=supplier.uuid,
                    name="Velas LED",
                    quantity=30,
                    estimated_unit_price=Decimal("12.50"),
                )
            )

        assert item.wedding == wedding
        assert item.expense == expense
        assert item.contract is None
        assert item.supplier == supplier
        assert item.estimated_unit_price == Decimal("12.50")

    def test_create_rejects_both_contract_and_expense(self, user: Any) -> None:
        wedding, contract = _setup_item_context(user)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ItemService.create(
                    ItemIn(
                        contract=contract.uuid,
                        expense=expense.uuid,
                        name="Conflito",
                    )
                )
        assert exc_info.value.code == "item_multiple_financial_parents"

    def test_update_swaps_expense_to_contract_atomically(self, user: Any) -> None:
        """PATCH com expense=None e contract=<uuid> troca o vínculo e limpa supplier."""
        wedding, contract = _setup_item_context(user)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        supplier = SupplierFactory(company=user.company)
        item = ItemFactory(
            wedding=wedding,
            contract=None,
            expense=expense,
            supplier=supplier,
        )

        with tenant_context(user.company):
            updated = ItemService.update(
                item,
                ItemPatchIn(
                    expense=None,
                    contract=contract.uuid,
                    estimated_unit_price=Decimal("25.00"),
                ),
            )

        assert updated.expense is None
        assert updated.contract == contract
        assert updated.supplier is None
        assert updated.estimated_unit_price == Decimal("25.00")

    def test_create_rejects_expense_other_wedding_and_clears_supplier_with_contract(
        self, user: Any
    ) -> None:
        """Valida cross-wedding de expense e limpeza de supplier ao criar com contrato."""
        wedding, contract = _setup_item_context(user)
        other_wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=other_wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=other_wedding, budget=budget, company=user.company
        )
        other_expense = ExpenseFactory(
            wedding=other_wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        supplier = SupplierFactory(company=user.company)

        with tenant_context(user.company):
            with pytest.raises(DomainIntegrityError) as exc_info:
                ItemService.create(
                    ItemIn(
                        wedding=wedding.uuid,
                        expense=other_expense.uuid,
                        name="Cross Wedding",
                    )
                )
            assert exc_info.value.code == "item_expense_wedding_mismatch"

            with_contract = ItemService.create(
                ItemIn(
                    contract=contract.uuid,
                    supplier=supplier.uuid,
                    name="Item de Contrato",
                )
            )
        assert with_contract.supplier is None

    def test_update_rejects_both_parents_and_handles_supplier_direct_or_cross_tenant(
        self, user: Any
    ) -> None:
        """Valida conflito contract+expense e supplier direto/cross-tenant no PATCH."""
        wedding, contract = _setup_item_context(user)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        supplier = SupplierFactory(company=user.company)
        other_user = UserFactory()
        other_supplier = SupplierFactory(company=other_user.company)
        item = ItemFactory(wedding=wedding, contract=None, expense=None)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_conflict:
                ItemService.update(
                    item,
                    ItemPatchIn(contract=contract.uuid, expense=expense.uuid),
                )
            assert exc_conflict.value.code == "item_multiple_financial_parents"

            with pytest.raises(ObjectNotFoundError):
                ItemService.update(item, ItemPatchIn(supplier=other_supplier.uuid))

            updated = ItemService.update(
                item, ItemPatchIn(supplier=supplier.uuid, expense=expense.uuid)
            )
            assert updated.supplier == supplier
            assert updated.expense == expense

            cleared = ItemService.update(updated, ItemPatchIn(supplier=None))
            assert cleared.supplier is None

    def test_create_expense_cross_tenant_raises_not_found(self, user: Any) -> None:
        """Despesa de outro tenant é recusada na criação do item."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_budget = BudgetFactory(wedding=other_wedding, company=other_user.company)
        other_category = BudgetCategoryFactory(
            wedding=other_wedding, budget=other_budget, company=other_user.company
        )
        other_expense = ExpenseFactory(
            wedding=other_wedding,
            category=other_category,
            company=other_user.company,
            contract=None,
        )

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                ItemService.create(
                    ItemIn(expense=other_expense.uuid, name="Invasão Despesa")
                )
        assert exc_info.value.code == "expense_not_found_or_denied"
