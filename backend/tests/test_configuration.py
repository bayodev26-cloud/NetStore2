from app.config import DevelopmentConfig, ProductionConfig, TestingConfig, validate_config


def test_environment_configurations_are_separated():
    assert DevelopmentConfig.DEBUG is True
    assert TestingConfig.TESTING is True
    assert TestingConfig.SQLALCHEMY_DATABASE_URI == "sqlite:///:memory:"
    assert ProductionConfig.DEBUG is False
    assert ProductionConfig.SESSION_COOKIE_SECURE is True


def test_testing_config_does_not_require_real_secrets(app):
    validate_config(app)
