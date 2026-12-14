from app.db import normalize_database_url as norm


def test_supabase_style_urls_get_the_psycopg3_driver():
    pooler = "postgres://postgres.abcd:pw@aws-0-us-east-1.pooler.supabase.com:5432/postgres"
    assert norm(pooler) == "postgresql+psycopg://postgres.abcd:pw@aws-0-us-east-1.pooler.supabase.com:5432/postgres"
    assert norm("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert norm("  postgres://u:p@h/db \n") == "postgresql+psycopg://u:p@h/db"


def test_already_correct_and_sqlite_urls_are_untouched():
    assert norm("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert norm("sqlite:///./dev.db") == "sqlite:///./dev.db"
