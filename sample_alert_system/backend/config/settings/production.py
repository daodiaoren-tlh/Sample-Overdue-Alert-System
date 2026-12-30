"""Django生产环境配置"""
from .base import *  # noqa

# 调试模式关闭
DEBUG = False

# 允许的主机 - 生产环境必须明确指定
ALLOWED_HOSTS = [
    'your-domain.com',
    'api.your-domain.com',
    '127.0.0.1',
    'localhost',
]

# 静态文件配置优化
STATICFILES_STORAGE = 'django.contrib.staticfiles.storage.StaticFilesStorage'

# 安全配置
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'

# 日志配置 - 生产环境更严格的日志设置
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': os.path.join(BASE_DIR, 'logs/production.log'),
            'maxBytes': 1024 * 1024 * 5,  # 5MB
            'backupCount': 5,
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
        'core': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
        'apps': {
            'handlers': ['file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# 性能优化配置
CONN_MAX_AGE = 600  # 数据库连接保持时间（秒）

# 缓存配置 - 生产环境建议使用Redis
# CACHES = {
#     'default': {
#         'BACKEND': 'django_redis.cache.RedisCache',
#         'LOCATION': 'redis://127.0.0.1:6379/1',
#         'OPTIONS': {
#             'CLIENT_CLASS': 'django_redis.client.DefaultClient',
#         }
#     }
# }

# 生产环境特定的系统配置
SYSTEM_CONFIG.update({
    'DEBUG_API_CALLS': False,  # 生产环境不记录详细API调用
    'LOG_SMS_DELIVERY': True,  # 记录短信发送状态
    'LOG_WECHAT_DELIVERY': True,  # 记录微信消息发送状态
})