from __future__ import annotations

from dataclasses import replace

import pytest

from watchdog.config import load_config, validate_config

pytestmark = pytest.mark.unit


def test_repository_configuration_loads_and_validates():
    config = load_config()
    validate_config(config)
    assert len(config.targets) == 8
    assert len(config.expected_products) == 9
    assert config.max_internal_links_per_page == 12


def test_duplicate_target_ids_are_rejected():
    config = load_config()
    invalid = replace(config, targets=[*config.targets, config.targets[0]])
    with pytest.raises(ValueError, match="duplicate target id"):
        validate_config(invalid)


def test_non_https_target_is_rejected():
    config = load_config()
    first_target = replace(config.targets[0], url="http://example.com")
    invalid = replace(config, targets=[first_target, *config.targets[1:]])
    with pytest.raises(ValueError, match="absolute HTTPS URL"):
        validate_config(invalid)


def test_negative_link_limit_is_rejected():
    config = load_config()
    invalid = replace(config, max_internal_links_per_page=-1)
    with pytest.raises(ValueError, match="must not be negative"):
        validate_config(invalid)
