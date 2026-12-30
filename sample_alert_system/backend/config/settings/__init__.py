# 导入开发环境配置作为默认配置
from .development import *  # noqa

# 如果环境变量中指定了生产环境，则使用生产环境配置
import os
if os.environ.get('DJANGO_ENV') == 'production':
    from .production import *  # noqa
elif os.environ.get('DJANGO_ENV') == 'testing':
    from .testing import *  # noqa