"""Testes de regressão para guardas de integridade e storage de contratos (PR A)."""

from decimal import Decimal
from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.schemas import ContractIn, ContractPatchIn
from apps.contracts.services import ContractAddendumService, ContractService
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import ContractFactory as _ContractFactory
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.core.exceptions import BusinessRuleViolation
from apps.suppliers.models import Supplier
from apps.tenants.context import tenant_context
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ContractAddendumFactory(*args: Any, **kwargs: Any) -> ContractAddendum:
    return cast(ContractAddendum, _ContractAddendumFactory(*args, **kwargs))


@pytest.mark.django_db
class TestContractIntegrityGuards:
    """Valida BR-SUP-03, extensões permitidas, presigned GET e limpeza R2."""

    def test_create_contract_blocks_inactive_supplier(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        inactive_supplier = SupplierFactory(company=user.company, is_active=False)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ContractService.create(
                    ContractIn(
                        wedding=wedding.uuid,
                        contract_type="SUPPLIER",
                        supplier=inactive_supplier.uuid,
                        name="Buffet Inativo",
                        total_amount=Decimal("1000.00"),
                    )
                )

        assert exc_info.value.code == "supplier_inactive"

    def test_update_contract_blocks_switching_to_inactive_supplier(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        active_supplier = SupplierFactory(company=user.company, is_active=True)
        inactive_supplier = SupplierFactory(company=user.company, is_active=False)
        contract = ContractFactory(
            wedding=wedding,
            contract_type="SUPPLIER",
            supplier=active_supplier,
            status="DRAFT",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ContractService.update(
                    contract, ContractPatchIn(supplier=inactive_supplier.uuid)
                )

        assert exc_info.value.code == "supplier_inactive"

    @pytest.mark.parametrize("filename", ["minuta.docx", "planilha.xlsx", "nota.txt"])
    def test_generate_upload_url_rejects_unsupported_extension(
        self, user: Any, settings: Any, filename: str
    ) -> None:
        settings.AWS_STORAGE_BUCKET_NAME = "test-bucket"
        wedding = WeddingFactory(user_context=user)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                ContractService.generate_upload_url(
                    wedding_id=wedding.uuid,
                    filename=filename,
                    storage_service=MagicMock(),
                )

        assert exc_info.value.code == "unsupported_file_type"

    def test_download_url_endpoint_and_isolation(
        self, auth_client: Any, user: Any, settings: Any
    ) -> None:
        settings.AWS_STORAGE_BUCKET_NAME = "test-bucket"
        wedding = WeddingFactory(company=user.company)
        contract_with_file = ContractFactory(
            wedding=wedding,
            pdf_file=f"contracts/{user.company.uuid}/{wedding.uuid}/abc/contrato.pdf",
        )
        contract_empty = ContractFactory(wedding=wedding, pdf_file=None)
        other_user: Any = _UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_contract = ContractFactory(
            wedding=other_wedding,
            pdf_file=f"contracts/{other_user.company.uuid}/{other_wedding.uuid}/x/c.pdf",
        )

        mock_storage = MagicMock()
        mock_storage.generate_presigned_get_url.return_value = "https://r2.test/signed"
        previous_storage = ContractService._storage_service
        ContractService.set_storage_service(mock_storage)
        try:
            res_ok = auth_client.get(
                f"/api/v1/contracts/{contract_with_file.uuid}/download-url/"
            )
            assert res_ok.status_code == 200
            assert res_ok.json()["download_url"] == "https://r2.test/signed"

            res_empty = auth_client.get(
                f"/api/v1/contracts/{contract_empty.uuid}/download-url/"
            )
            assert res_empty.status_code == 422

            res_other = auth_client.get(
                f"/api/v1/contracts/{other_contract.uuid}/download-url/"
            )
            assert res_other.status_code == 404
        finally:
            ContractService._storage_service = previous_storage

    def test_delete_contract_and_addendum_schedule_storage_cleanup(
        self, user: Any, mocker: Any, django_capture_on_commit_callbacks: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        contract_key = f"contracts/{user.company.uuid}/{wedding.uuid}/1/c.pdf"
        addendum_key = f"contracts/{user.company.uuid}/{wedding.uuid}/2/a.pdf"
        contract = ContractFactory(
            wedding=wedding, status="DRAFT", pdf_file=contract_key
        )
        addendum = ContractAddendumFactory(
            contract=contract, status="PENDING", pdf_file=addendum_key
        )
        mock_schedule = mocker.patch(
            "apps.contracts.services.contract_service._schedule_storage_delete"
        )
        mock_addendum_schedule = mocker.patch(
            "apps.contracts.services.contract_addendum_service._schedule_storage_delete"
        )

        with tenant_context(user.company):
            ContractAddendumService.delete(contract.uuid, addendum.uuid)
            ContractService.delete(contract)

        mock_addendum_schedule.assert_called_once()
        assert mock_addendum_schedule.call_args.args[1] == addendum_key
        mock_schedule.assert_called_once()
        assert mock_schedule.call_args.args[1] == contract_key
