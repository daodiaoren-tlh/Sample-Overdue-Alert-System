"""
系统部署与优化配置模块

此模块提供系统集成和部署优化相关的配置和工具函数，包括数据库连接池配置、缓存优化、
静态文件处理、日志配置和性能监控等功能。
"""
import os
import socket
from typing import Dict, Any, Optional
from django.conf import settings
from django.core.cache import cache
from django.db import connection


class DatabaseOptimizer:
    """数据库优化器 - 负责数据库连接池管理和查询优化"""
    
    @staticmethod
    def configure_connection_pool() -> Dict[str, Any]:
        """
        配置数据库连接池参数
        
        Returns:
            Dict[str, Any]: 数据库连接池配置参数
        """
        return {
            'ENGINE': 'django.db.backends.mysql',
            'CONN_MAX_AGE': 600,  # 连接最大存活时间（秒）
            'OPTIONS': {
                'charset': 'utf8mb4',
                'use_unicode': True,
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
                'connect_timeout': 10,
                'read_timeout': 30,
                'write_timeout': 30,
                # 连接池配置 (需要安装数据库连接池库如 django-db-connection-pool)
                'pool_size': 10,
                'max_overflow': 20,
                'pool_timeout': 30,
                'pool_recycle': 1800
            }
        }
    
    @staticmethod
    def optimize_query(queryset, prefetch_related=None, select_related=None):
        """
        优化数据库查询
        
        Args:
            queryset: Django查询集
            prefetch_related: 需要预加载的多对多/一对多关系
            select_related: 需要预加载的外键关系
            
        Returns:
            优化后的查询集
        """
        if select_related:
            queryset = queryset.select_related(*select_related)
        if prefetch_related:
            queryset = queryset.prefetch_related(*prefetch_related)
        return queryset
    
    @staticmethod
    def get_db_stats() -> Dict[str, Any]:
        """
        获取数据库统计信息
        
        Returns:
            Dict[str, Any]: 数据库连接和性能统计
        """
        return {
            'connection_count': len(connection.queries),
            'query_count': len(connection.queries),
            'database_name': settings.DATABASES['default']['NAME'] if 'default' in settings.DATABASES else 'Unknown',
            'database_engine': settings.DATABASES['default']['ENGINE'] if 'default' in settings.DATABASES else 'Unknown',
        }


class CacheManager:
    """缓存管理器 - 负责缓存配置和操作优化"""
    
    @staticmethod
    def get_cache_config() -> Dict[str, Any]:
        """
        获取缓存配置
        
        Returns:
            Dict[str, Any]: 缓存配置参数
        """
        # 根据环境选择适当的缓存后端
        if settings.DEBUG:
            return {
                'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
                'LOCATION': 'sample_alert_system_cache',
                'TIMEOUT': 300,
                'OPTIONS': {
                    'MAX_ENTRIES': 10000
                }
            }
        else:
            return {
                'BACKEND': 'django.core.cache.backends.redis.RedisCache',
                'LOCATION': settings.REDIS_URL if hasattr(settings, 'REDIS_URL') else 'redis://localhost:6379/1',
                'TIMEOUT': 3600,
                'OPTIONS': {
                    'CLIENT_CLASS': 'django_redis.client.DefaultClient',
                    'CONNECTION_POOL_KWARGS': {
                        'max_connections': 50,
                        'decode_responses': True
                    },
                    'COMPRESSOR': 'django_redis.compressors.lz4.Lz4Compressor',
                    'IGNORE_EXCEPTIONS': True,
                },
                'KEY_PREFIX': 'sample_alert_system'
            }
    
    @staticmethod
    def set_with_ttl(key: str, value: Any, ttl: int = 3600) -> bool:
        """
        设置缓存并指定过期时间
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒）
            
        Returns:
            bool: 是否设置成功
        """
        try:
            return cache.set(key, value, timeout=ttl)
        except Exception as e:
            # 记录缓存错误但不阻止程序继续运行
            import logging
            logger = logging.getLogger('system.deployment')
            logger.error(f"缓存设置失败: {key}, 错误: {str(e)}")
            return False
    
    @staticmethod
    def clear_pattern(pattern: str) -> int:
        """
        清除匹配模式的缓存
        
        Args:
            pattern: 缓存键模式，支持通配符
            
        Returns:
            int: 清除的缓存数量
        """
        if hasattr(settings, 'CACHES') and 'default' in settings.CACHES and \
           'django_redis' in settings.CACHES['default']['BACKEND']:
            try:
                from django_redis import get_redis_connection
                conn = get_redis_connection()
                keys = conn.keys(pattern)
                if keys:
                    return conn.delete(*keys)
            except Exception as e:
                import logging
                logger = logging.getLogger('system.deployment')
                logger.error(f"缓存清除失败: {pattern}, 错误: {str(e)}")
        return 0


class StaticFileOptimizer:
    """静态文件优化器 - 负责静态文件处理和压缩"""
    
    @staticmethod
    def get_static_config() -> Dict[str, Any]:
        """
        获取静态文件配置
        
        Returns:
            Dict[str, Any]: 静态文件配置参数
        """
        base_dir = settings.BASE_DIR
        return {
            'STATIC_URL': '/static/',
            'STATIC_ROOT': os.path.join(base_dir, 'staticfiles'),
            'STATICFILES_DIRS': [
                os.path.join(base_dir, 'static'),
            ],
            'STATICFILES_FINDERS': [
                'django.contrib.staticfiles.finders.FileSystemFinder',
                'django.contrib.staticfiles.finders.AppDirectoriesFinder',
            ],
            # 生产环境可配置静态文件CDN
            'STATIC_CDN_URL': settings.STATIC_URL if not hasattr(settings, 'STATIC_CDN_URL') else settings.STATIC_CDN_URL
        }
    
    @staticmethod
    def get_media_config() -> Dict[str, Any]:
        """
        获取媒体文件配置
        
        Returns:
            Dict[str, Any]: 媒体文件配置参数
        """
        base_dir = settings.BASE_DIR
        return {
            'MEDIA_URL': '/media/',
            'MEDIA_ROOT': os.path.join(base_dir, 'media'),
            # 生产环境可配置媒体文件CDN
            'MEDIA_CDN_URL': settings.MEDIA_URL if not hasattr(settings, 'MEDIA_CDN_URL') else settings.MEDIA_CDN_URL
        }


class LoggingConfigurer:
    """日志配置器 - 负责系统日志配置"""
    
    @staticmethod
    def get_logging_config() -> Dict[str, Any]:
        """
        获取日志配置
        
        Returns:
            Dict[str, Any]: 日志配置参数
        """
        log_dir = os.path.join(settings.BASE_DIR, 'logs')
        
        # 确保日志目录存在
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        return {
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
                'json': {
                    '()': 'pythonjsonlogger.jsonlogger.JsonFormatter',
                    'fmt': '%(asctime)s %(levelname)s %(name)s %(message)s',
                    'datefmt': '%Y-%m-%d %H:%M:%S'
                }
            },
            'filters': {
                'require_debug_true': {
                    '()': 'django.utils.log.RequireDebugTrue',
                },
                'require_debug_false': {
                    '()': 'django.utils.log.RequireDebugFalse',
                },
            },
            'handlers': {
                'console': {
                    'level': 'INFO',
                    'filters': ['require_debug_true'],
                    'class': 'logging.StreamHandler',
                    'formatter': 'simple'
                },
                'file': {
                    'level': 'INFO',
                    'class': 'logging.handlers.TimedRotatingFileHandler',
                    'filename': os.path.join(log_dir, 'django.log'),
                    'when': 'midnight',
                    'backupCount': 14,
                    'formatter': 'verbose'
                },
                'error_file': {
                    'level': 'ERROR',
                    'class': 'logging.handlers.TimedRotatingFileHandler',
                    'filename': os.path.join(log_dir, 'error.log'),
                    'when': 'midnight',
                    'backupCount': 14,
                    'formatter': 'verbose'
                },
                'api_file': {
                    'level': 'INFO',
                    'class': 'logging.handlers.TimedRotatingFileHandler',
                    'filename': os.path.join(log_dir, 'api.log'),
                    'when': 'midnight',
                    'backupCount': 14,
                    'formatter': 'json'
                },
                'mail_admins': {
                    'level': 'ERROR',
                    'class': 'django.utils.log.AdminEmailHandler',
                    'filters': ['require_debug_false'],
                },
            },
            'loggers': {
                'django': {
                    'handlers': ['console', 'file', 'error_file'],
                    'propagate': True,
                },
                'django.request': {
                    'handlers': ['mail_admins', 'error_file'],
                    'level': 'ERROR',
                    'propagate': False,
                },
                'api': {
                    'handlers': ['api_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
                'system': {
                    'handlers': ['file', 'error_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
                'samples': {
                    'handlers': ['file', 'error_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
                'alerts': {
                    'handlers': ['file', 'error_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
                'interfaces': {
                    'handlers': ['file', 'error_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
                'statistics': {
                    'handlers': ['file', 'error_file'],
                    'level': 'INFO',
                    'propagate': False,
                },
            },
        }


class SystemMonitor:
    """系统监控工具 - 负责收集系统性能和状态信息"""
    
    @staticmethod
    def get_system_info() -> Dict[str, Any]:
        """
        获取系统信息
        
        Returns:
            Dict[str, Any]: 系统信息字典
        """
        import platform
        import psutil
        
        try:
            memory = psutil.virtual_memory()
            cpu_percent = psutil.cpu_percent(interval=1)
            disk = psutil.disk_usage('/') if platform.system() != 'Windows' else psutil.disk_usage('C:')
            
            return {
                'hostname': socket.gethostname(),
                'ip_address': socket.gethostbyname(socket.gethostname()),
                'os': platform.system(),
                'os_version': platform.version(),
                'python_version': platform.python_version(),
                'memory_total': memory.total,
                'memory_available': memory.available,
                'memory_used_percent': memory.percent,
                'cpu_percent': cpu_percent,
                'disk_total': disk.total,
                'disk_used': disk.used,
                'disk_free': disk.free,
                'disk_used_percent': disk.percent,
                'process_count': len(psutil.pids()),
            }
        except Exception as e:
            import logging
            logger = logging.getLogger('system.deployment')
            logger.error(f"获取系统信息失败: {str(e)}")
            return {
                'hostname': socket.gethostname(),
                'error': str(e),
            }
    
    @staticmethod
    def get_app_info() -> Dict[str, Any]:
        """
        获取应用程序信息
        
        Returns:
            Dict[str, Any]: 应用程序信息字典
        """
        from django.utils import timezone
        
        return {
            'app_name': '检验科标本超时未检预警软件',
            'app_version': '1.0.0',
            'debug_mode': settings.DEBUG,
            'current_time': timezone.now().isoformat(),
            'installed_apps': list(settings.INSTALLED_APPS),
            'middleware': list(settings.MIDDLEWARE),
            'language_code': settings.LANGUAGE_CODE,
            'time_zone': settings.TIME_ZONE,
        }


class PerformanceOptimizer:
    """性能优化器 - 提供系统性能优化工具"""
    
    @staticmethod
    def get_gunicorn_config() -> Dict[str, Any]:
        """
        获取Gunicorn配置参数
        
        Returns:
            Dict[str, Any]: Gunicorn配置参数
        """
        import multiprocessing
        workers = multiprocessing.cpu_count() * 2 + 1
        
        return {
            'workers': workers,
            'worker_class': 'gevent',
            'worker_connections': 1000,
            'timeout': 30,
            'keepalive': 2,
            'max_requests': 1000,
            'max_requests_jitter': 100,
            'loglevel': 'info',
            'bind': '0.0.0.0:8000',
            'accesslog': os.path.join(settings.BASE_DIR, 'logs', 'gunicorn_access.log') if hasattr(settings, 'BASE_DIR') else None,
            'errorlog': os.path.join(settings.BASE_DIR, 'logs', 'gunicorn_error.log') if hasattr(settings, 'BASE_DIR') else None,
            'capture_output': True,
        }
    
    @staticmethod
    def get_nginx_config() -> str:
        """
        获取Nginx配置示例
        
        Returns:
            str: Nginx配置字符串
        """
        return """
server {
    listen 80;
    server_name example.com;
    
    # 重定向HTTP到HTTPS（生产环境）
    # return 301 https://$host$request_uri;
    
    # 静态文件服务
    location /static/ {
        alias /path/to/staticfiles/;
        expires 30d;
        add_header Cache-Control "public, no-transform";
    }
    
    # 媒体文件服务
    location /media/ {
        alias /path/to/media/;
        expires 1d;
    }
    
    # API请求代理
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # 增加请求超时设置
        proxy_connect_timeout 60s;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
        
        # 启用压缩
        gzip on;
        gzip_comp_level 6;
        gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
    }
}
        """
    
    @staticmethod
    def get_celery_config() -> Dict[str, Any]:
        """
        获取Celery配置参数
        
        Returns:
            Dict[str, Any]: Celery配置参数
        """
        return {
            'broker_url': settings.REDIS_URL if hasattr(settings, 'REDIS_URL') else 'redis://localhost:6379/0',
            'result_backend': settings.REDIS_URL if hasattr(settings, 'REDIS_URL') else 'redis://localhost:6379/0',
            'accept_content': ['json'],
            'task_serializer': 'json',
            'result_serializer': 'json',
            'timezone': settings.TIME_ZONE if hasattr(settings, 'TIME_ZONE') else 'Asia/Shanghai',
            'enable_utc': True,
            'task_track_started': True,
            'worker_prefetch_multiplier': 1,
            'task_acks_late': True,
            'worker_max_tasks_per_child': 1000,
            'worker_disable_rate_limits': True,
            # 任务路由配置
            'task_routes': {
                'apps.samples.tasks.*': {'queue': 'samples'},
                'apps.alerts.tasks.*': {'queue': 'alerts'},
                'apps.interfaces.tasks.*': {'queue': 'interfaces'},
                'apps.statistics.tasks.*': {'queue': 'statistics'},
            },
        }


class SecurityOptimizer:
    """安全优化器 - 提供系统安全相关配置"""
    
    @staticmethod
    def get_security_config() -> Dict[str, Any]:
        """
        获取安全配置参数
        
        Returns:
            Dict[str, Any]: 安全配置参数
        """
        return {
            # CSRF保护
            'CSRF_COOKIE_SECURE': not settings.DEBUG,
            'CSRF_COOKIE_HTTPONLY': True,
            'CSRF_COOKIE_SAMESITE': 'Lax',
            
            # Session安全
            'SESSION_COOKIE_SECURE': not settings.DEBUG,
            'SESSION_COOKIE_HTTPONLY': True,
            'SESSION_COOKIE_SAMESITE': 'Lax',
            'SESSION_EXPIRE_AT_BROWSER_CLOSE': True,
            'SESSION_SAVE_EVERY_REQUEST': False,
            'SESSION_COOKIE_AGE': 1209600,  # 2周
            
            # XSS保护
            'X_FRAME_OPTIONS': 'DENY',
            'SECURE_BROWSER_XSS_FILTER': True,
            'SECURE_CONTENT_TYPE_NOSNIFF': True,
            
            # HSTS配置（仅生产环境）
            'SECURE_HSTS_SECONDS': 31536000 if not settings.DEBUG else 0,
            'SECURE_HSTS_INCLUDE_SUBDOMAINS': not settings.DEBUG,
            'SECURE_HSTS_PRELOAD': not settings.DEBUG,
            
            # 允许的主机
            'ALLOWED_HOSTS': settings.ALLOWED_HOSTS if hasattr(settings, 'ALLOWED_HOSTS') else ['*'],
            
            # 敏感信息保护
            'SECURE_REFERRER_POLICY': 'same-origin',
            
            # CORS配置（跨域资源共享）
            'CORS_ORIGIN_ALLOW_ALL': False,
            'CORS_ORIGIN_WHITELIST': [
                'http://localhost:3000',
                'http://127.0.0.1:3000',
                # 生产环境添加实际域名
            ],
            'CORS_ALLOW_CREDENTIALS': True,
            'CORS_ALLOW_METHODS': [
                'GET',
                'POST',
                'PUT',
                'PATCH',
                'DELETE',
                'OPTIONS'
            ],
            'CORS_ALLOW_HEADERS': [
                'Authorization',
                'Content-Type',
                'Accept',
                'Origin',
                'X-Requested-With',
                'X-CSRFToken',
            ],
        }
    
    @staticmethod
    def get_rate_limit_config() -> Dict[str, Any]:
        """
        获取速率限制配置
        
        Returns:
            Dict[str, Any]: 速率限制配置参数
        """
        return {
            # API速率限制
            'DEFAULT_THROTTLE_CLASSES': [
                'rest_framework.throttling.AnonRateThrottle',
                'rest_framework.throttling.UserRateThrottle'
            ],
            'DEFAULT_THROTTLE_RATES': {
                'anon': '100/day',
                'user': '1000/day',
                'login': '10/hour',  # 登录接口限制
                'api': '100/minute',  # API接口限制
            },
        }


# 系统集成与部署优化工具类
class DeploymentManager:
    """部署管理器 - 提供系统部署和集成的主要接口"""
    
    @staticmethod
    def get_deployment_config(env: str = 'development') -> Dict[str, Any]:
        """
        获取特定环境的部署配置
        
        Args:
            env: 环境名称 ('development', 'testing', 'production')
            
        Returns:
            Dict[str, Any]: 部署配置字典
        """
        config = {
            'database': DatabaseOptimizer.configure_connection_pool(),
            'cache': CacheManager.get_cache_config(),
            'static': StaticFileOptimizer.get_static_config(),
            'media': StaticFileOptimizer.get_media_config(),
            'logging': LoggingConfigurer.get_logging_config(),
            'security': SecurityOptimizer.get_security_config(),
            'rate_limit': SecurityOptimizer.get_rate_limit_config(),
        }
        
        # 根据环境调整配置
        if env == 'production':
            # 生产环境特定配置
            config['database']['CONN_MAX_AGE'] = 300
            config['cache']['TIMEOUT'] = 3600
            config['security']['DEBUG'] = False
        elif env == 'testing':
            # 测试环境特定配置
            config['database']['CONN_MAX_AGE'] = 0
            config['cache']['TIMEOUT'] = 300
            config['security']['DEBUG'] = True
        else:
            # 开发环境特定配置
            config['database']['CONN_MAX_AGE'] = 0
            config['cache']['TIMEOUT'] = 60
            config['security']['DEBUG'] = True
        
        return config
    
    @staticmethod
    def validate_environment() -> Dict[str, Any]:
        """
        验证环境配置是否正确
        
        Returns:
            Dict[str, Any]: 验证结果，包含success标志和错误信息
        """
        errors = []
        warnings = []
        
        # 检查必要的环境变量
        required_env_vars = [
            'DJANGO_SETTINGS_MODULE',
        ]
        
        for var in required_env_vars:
            if var not in os.environ:
                warnings.append(f"环境变量 {var} 未设置")
        
        # 检查数据库连接
        try:
            from django.db import connections
            for conn in connections.all():
                conn.ensure_connection()
        except Exception as e:
            errors.append(f"数据库连接失败: {str(e)}")
        
        # 检查缓存连接
        try:
            cache_status = cache.set('test_key', 'test_value', timeout=1)
            if not cache_status:
                warnings.append("缓存连接可能存在问题")
            cache.delete('test_key')
        except Exception as e:
            warnings.append(f"缓存连接警告: {str(e)}")
        
        # 检查静态文件目录
        static_dir = os.path.join(settings.BASE_DIR, 'staticfiles') if hasattr(settings, 'BASE_DIR') else None
        if static_dir and not os.path.exists(static_dir):
            warnings.append(f"静态文件目录不存在: {static_dir}")
        
        return {
            'success': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'system_info': SystemMonitor.get_system_info(),
            'app_info': SystemMonitor.get_app_info(),
        }
    
    @staticmethod
    def prepare_deployment() -> Dict[str, Any]:
        """
        准备部署环境
        
        Returns:
            Dict[str, Any]: 部署准备结果
        """
        import subprocess
        
        results = {
            'collectstatic': False,
            'migrate': False,
            'compilemessages': False,
            'build_info': {},
        }
        
        # 收集静态文件
        try:
            subprocess.run(
                ['python', 'manage.py', 'collectstatic', '--noinput'],
                check=True,
                capture_output=True,
                text=True
            )
            results['collectstatic'] = True
        except subprocess.CalledProcessError as e:
            results['collectstatic_error'] = e.stderr
        
        # 运行数据库迁移
        try:
            subprocess.run(
                ['python', 'manage.py', 'migrate', '--noinput'],
                check=True,
                capture_output=True,
                text=True
            )
            results['migrate'] = True
        except subprocess.CalledProcessError as e:
            results['migrate_error'] = e.stderr
        
        # 编译消息文件（如果需要）
        try:
            subprocess.run(
                ['python', 'manage.py', 'compilemessages', '--noinput'],
                check=True,
                capture_output=True,
                text=True
            )
            results['compilemessages'] = True
        except subprocess.CalledProcessError as e:
            # 编译消息文件失败不是致命错误
            results['compilemessages_error'] = e.stderr
        
        # 生成构建信息
        results['build_info'] = {
            'timestamp': SystemMonitor.get_app_info()['current_time'],
            'hostname': SystemMonitor.get_system_info()['hostname'],
        }
        
        return results