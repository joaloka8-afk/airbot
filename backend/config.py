from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://postgres:postgres@localhost:5432/airbot"

    # Polymarket (EVM wallet on Polygon)
    poly_private_key: str = ""
    poly_api_key: str = ""
    poly_api_secret: str = ""
    poly_api_passphrase: str = ""
    poly_host: str = "https://clob.polymarket.com"

    # Kalshi
    kalshi_api_key_id: str = ""
    kalshi_private_key_pem: str = ""   # RSA private key in PEM format
    kalshi_base_url: str = "https://trading-api.kalshi.com/trade-api/v2"

    # Bot config
    starting_balance: float = 200.0
    min_spread: float = 0.03          # 3 cents minimum spread to trade
    max_trade_size: float = 20.0       # max $ per leg
    poll_interval: float = 1.5         # seconds between price checks
    enable_trading: bool = False       # safety flag — set True to go live

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
