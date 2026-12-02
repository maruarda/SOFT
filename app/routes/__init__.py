from flask import Flask


def register_blueprints(app: Flask) -> None:
    from .auth import bp as auth_bp
    from .friends import bp as friends_bp
    from .items import bp as items_bp
    from .main import bp as main_bp
    from .rachas import bp as rachas_bp
    from .settlements import bp as settlements_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(friends_bp)
    app.register_blueprint(rachas_bp)
    app.register_blueprint(items_bp)
    app.register_blueprint(settlements_bp)
