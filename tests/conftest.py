import pytest

# pytest-homeassistant-custom-component 0.13.357 faz
# patch("habluetooth.util.recover_adapter"), que o habluetooth 10 removeu.
# O shim evita erro de fixture nos testes (nenhum deles usa bluetooth).
try:
    import habluetooth.util as _hbu

    if not hasattr(_hbu, "recover_adapter"):
        _hbu.recover_adapter = lambda *args, **kwargs: None
except Exception:  # noqa: BLE001
    pass

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def _habilita_custom(enable_custom_integrations):
    """Permite que o HA de teste carregue custom_components/."""
    yield
