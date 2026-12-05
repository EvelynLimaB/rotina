import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def _habilita_custom(enable_custom_integrations):
    """Permite que o HA de teste carregue custom_components/."""
    yield
