from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Apify
    apify_api_token: str
    apify_employee_actor: str = "harvestapi/linkedin-company-employees"
    apify_jobs_actor: str = "curious_coder/linkedin-jobs-scraper"
    apify_profile_actor: str = "harvestapi/linkedin-profile-search"

    # Bing News
    bing_news_api_key: str
    bing_news_endpoint: str = "https://api.bing.microsoft.com/v7.0/news/search"

    # OpenAI
    openai_api_key: str
    openai_analysis_model: str = "gpt-4o"
    openai_classify_model: str = "gpt-4o-mini"

    # Database
    database_url: str = "sqlite:///./linkedin_insights.db"

    # Scheduler
    scheduler_timezone: str = "America/New_York"

    # Role categories for LLM classification — extend freely
    role_categories: dict[str, str] = {
        "gtm_ai": "Customer-facing technical roles selling, deploying, or supporting AI products (e.g. Solutions Engineer, Forward Deployed Engineer, AI Sales Engineer, Build @ company)",
        "ml_research": "Model training, pre-training, fine-tuning, RLHF, alignment research",
        "ml_engineering": "MLOps, model serving, training infrastructure, LLMOps",
        "software_engineering": "General software / backend / fullstack engineering not specifically ML",
        "product": "Product management or product design",
        "data_science": "Analytics, BI, data analysis, experimentation",
        "recruiting_hr": "Talent acquisition, HR, people operations",
        "marketing": "Marketing, content, brand, growth",
        "finance_legal": "Finance, accounting, legal, compliance",
        "operations": "Business operations, strategy, partnerships",
    }


settings = Settings()
