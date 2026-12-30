# 标本超时未检预警软件 - 性能优化配置
# 此文件包含用于提升系统性能的Django设置

# 导入基础配置
from .settings import *

# 缓存配置优化
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_URL", "redis://redis:6379/1"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "COMPRESSOR": "django_redis.compressors.zlib.ZlibCompressor",  # 启用压缩
            "PICKLE_VERSION": -1,  # 使用最新的pickle协议
            "SOCKET_CONNECT_TIMEOUT": 5,  # 连接超时时间
            "SOCKET_TIMEOUT": 5,  # 套接字超时时间
        },
        "KEY_PREFIX": "sample_alert",
        "TIMEOUT": 3600,  # 默认缓存时间1小时
    },
    # 页面缓存
    "pages": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_URL", "redis://redis:6379/2"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
        "KEY_PREFIX": "sample_alert_pages",
        "TIMEOUT": 600,  # 页面缓存10分钟
    },
    # 会话缓存
    "session": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": os.getenv("REDIS_URL", "redis://redis:6379/3"),
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
        },
        "KEY_PREFIX": "sample_alert_session",
    },
}

# 会话配置
SESSION_ENGINE = "django.contrib.sessions.backends.cache"
SESSION_CACHE_ALIAS = "session"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG  # 生产环境使用HTTPS
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_SAVE_EVERY_REQUEST = False
SESSION_COOKIE_AGE = 3600  # 会话过期时间1小时

# 静态文件配置
STATICFILES_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"

# 数据库优化配置
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql_psycopg2",
        "NAME": os.getenv("DB_NAME", "sample_alert_db"),
        "USER": os.getenv("DB_USER", "sample_alert_user"),
        "PASSWORD": os.getenv("DB_PASSWORD", "sample_alert_password"),
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
        "OPTIONS": {
            "connect_timeout": 10,
            "application_name": "sample_alert_system",
            "client_encoding": "UTF8",
        },
        "ATOMIC_REQUESTS": True,  # 将每个视图包装在数据库事务中
        "CONN_MAX_AGE": 600,  # 数据库连接最大保留时间10分钟
        "TIME_ZONE": "Asia/Shanghai",
    }
}

# ORM查询优化
# 禁用Django的事务自动回滚检查，提升性能
# 注意：这可能会影响某些测试场景，但在生产环境可以提高性能
if not DEBUG:
    DEFAULT_DB_ALIAS = 'default'

# HTTP缓存控制
USE_ETAGS = True  # 启用ETag以提高缓存效率

# Middleware优化
MIDDLEWARE = [
    # 安全相关中间件
    "django.middleware.security.SecurityMiddleware",
    
    # 压缩响应内容
    "django.middleware.gzip.GZipMiddleware",
    
    # 静态文件服务中间件
    "django.contrib.staticfiles.middleware.StaticFilesMiddleware",
    
    # 会话中间件
    "django.contrib.sessions.middleware.SessionMiddleware",
    
    # 常见中间件
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    
    # 认证中间件
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    
    # 缓存中间件 - 放置在最后以缓存响应
    "django.middleware.cache.UpdateCacheMiddleware",
    "django.middleware.cache.FetchFromCacheMiddleware",
]

# 缓存中间件设置
CACHE_MIDDLEWARE_ALIAS = "default"
CACHE_MIDDLEWARE_SECONDS = 600  # 全局缓存时间10分钟
CACHE_MIDDLEWARE_KEY_PREFIX = "sample_alert_middleware"

# GZip压缩设置
GZIP_CONTENT_TYPES = [
    "text/html",
    "text/css",
    "text/javascript",
    "application/javascript",
    "application/json",
    "application/xml",
    "text/xml",
]

# 日志优化
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'filters': {
        'require_debug_true': {
            '()': 'django.utils.log.RequireDebugTrue',
        },
    },
    'handlers': {
        'console': {
            'level': 'INFO',
            'filters': ['require_debug_true'],
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
        'file': {
            'level': os.getenv('LOG_LEVEL', 'INFO'),
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.getenv('LOG_FILE', '/app/logs/app.log'),
            'formatter': 'verbose',
            'maxBytes': 1024 * 1024 * 10,  # 10MB
            'backupCount': 5,
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'propagate': True,
        },
        'sample_alert_system': {
            'handlers': ['console', 'file'],
            'level': os.getenv('LOG_LEVEL', 'INFO'),
            'propagate': False,
        },
        'django.db.backends': {
            'handlers': ['file'],
            'level': 'WARNING',  # 只记录警告和错误，避免大量SQL日志
            'propagate': False,
        },
    },
}

# 分页优化
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,  # 默认每页20条记录
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
        'rest_framework.parsers.FormParser',
        'rest_framework.parsers.MultiPartParser',
    ],
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle'
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': '100/day',  # 匿名用户每天100次请求
        'user': '1000/day'  # 登录用户每天1000次请求
    },
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.SessionAuthentication',
        'rest_framework.authentication.TokenAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    'SEARCH_PARAM': 'search',
    'ORDERING_PARAM': 'ordering',
    'MAX_PAGE_SIZE': 100,  # 最大页面大小限制
}

# Celery优化配置
if 'CELERY_BROKER_URL' in os.environ:
    CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://redis:6379/0')
    CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://redis:6379/0')
    CELERY_ACCEPT_CONTENT = ['application/json']
    CELERY_RESULT_SERIALIZER = 'json'
    CELERY_TASK_SERIALIZER = 'json'
    CELERY_TIMEZONE = 'Asia/Shanghai'
    
    # 任务路由
    CELERY_ROUTES = {
        'sample_alert_system.tasks.check_overdue_samples': {'queue': 'alerts'},
        'sample_alert_system.tasks.send_alert_notifications': {'queue': 'notifications'},
        'sample_alert_system.tasks.cleanup_old_data': {'queue': 'maintenance'},
    }
    
    # 任务超时设置
    CELERY_TASK_SOFT_TIME_LIMIT = 60  # 软超时60秒
    CELERY_TASK_TIME_LIMIT = 120  # 硬超时120秒
    
    # 任务重试设置
    CELERY_TASK_RETRY_POLICY = {
        'max_retries': 3,
        'interval_start': 0,
        'interval_step': 0.2,
        'interval_max': 0.5,
    }

# 应用配置
INSTALLED_APPS = INSTALLED_APPS + [
    'django_filters',
    'corsheaders',
]

# CORS配置
CORS_ALLOWED_ORIGINS = [
    "http://localhost",
    "http://localhost:8080",
    "http://127.0.0.1",
    "http://127.0.0.1:8080",
]

# 添加CORS中间件
MIDDLEWARE = ['corsheaders.middleware.CorsMiddleware'] + MIDDLEWARE

# 减少内存使用的设置
if not DEBUG:
    TEMPLATES[0]['OPTIONS']['debug'] = False  # 禁用模板调试
    
    # 生产环境禁用调试工具栏
    if 'debug_toolbar.middleware.DebugToolbarMiddleware' in MIDDLEWARE:
        MIDDLEWARE.remove('debug_toolbar.middleware.DebugToolbarMiddleware')
    
    if 'debug_toolbar' in INSTALLED_APPS:
        INSTALLED_APPS.remove('debug_toolbar')

# 减少数据库查询的设置
# 禁用Django的自动应用数据库迁移检查
if not DEBUG:
    SKIP_SOUTH_TESTS = True
    SOUTH_TESTS_MIGRATE = False

# 性能监控相关设置
ENABLE_PERFORMANCE_MONITORING = os.getenv('ENABLE_PERFORMANCE_MONITORING', 'False').lower() == 'true'
if ENABLE_PERFORMANCE_MONITORING:
    INSTALLED_APPS = INSTALLED_APPS + ['silk']
    MIDDLEWARE = [
        'silk.middleware.SilkyMiddleware',
    ] + MIDDLEWARE
    
    SILKY_PYTHON_PROFILER = True
    SILKY_META = True
    SILKY_AUTHENTICATION = True
    SILKY_AUTHORISATION = True
    SILKY_PERMISSIONS = lambda user: user.is_superuser
    SILKY_MAX_RECORDED_REQUESTS = 1000

# 禁用不需要的功能以提高性能
if not DEBUG:
    # 禁用Django的浏览器扩展检查
    DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
    
    # 限制请求大小
    DATA_UPLOAD_MAX_MEMORY_SIZE = 2621440  # 2.5MB
    
    # 优化模板加载
    TEMPLATES[0]['OPTIONS']['loaders'] = [
        ('django.template.loaders.cached.Loader', [
            'django.template.loaders.filesystem.Loader',
            'django.template.loaders.app_directories.Loader',
        ]),
    ]

# 其他性能相关设置
USE_TZ = True
USE_I18N = True
USE_L10N = True

# 静态文件版本控制
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.ManifestStaticFilesStorage'

# 配置优化的WSGI应用
WSGI_APPLICATION = 'sample_alert_system.wsgi.application'

# 优化Django的内部缓存
DJANGO_REDIS_IGNORE_EXCEPTIONS = True  # 忽略Redis错误，避免系统崩溃
DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS = True  # 记录Redis错误日志