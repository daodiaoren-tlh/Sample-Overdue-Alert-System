// 标本超时未检预警软件前端优化配置
// 此文件包含Vue项目的性能优化设置

module.exports = {
  // 项目基本路径
  publicPath: process.env.NODE_ENV === 'production' ? '/' : '/',
  
  // 构建输出目录
  outputDir: 'dist',
  
  // 静态资源目录
  assetsDir: 'static',
  
  // 是否在开发环境下通过eslint-loader在每次保存时lint代码
  lintOnSave: process.env.NODE_ENV === 'development',
  
  // 生产环境是否生成sourceMap
  productionSourceMap: false,
  
  // 开发服务器配置
  devServer: {
    port: process.env.VUE_APP_PORT || 8080,
    host: '0.0.0.0',
    open: true,
    overlay: {
      warnings: false,
      errors: true
    },
    // API代理配置
    proxy: {
      '/api': {
        target: process.env.VUE_APP_API_BASE_URL || 'http://localhost:8000',
        changeOrigin: true,
        pathRewrite: {
          '^/api': '/api'
        },
        timeout: 60000, // 超时时间设置为60秒
        proxyTimeout: 60000
      }
    },
    // 启用gzip压缩
    compress: true,
    // 优化开发服务器性能
    liveReload: true,
    hot: true,
    client: {
      overlay: {
        errors: true,
        warnings: false
      }
    }
  },
  
  // 配置webpack
  configureWebpack: {
    // 生产环境优化
    optimization: {
      // 分割代码块
      splitChunks: {
        chunks: 'all',
        cacheGroups: {
          // 提取第三方库
          vendor: {
            name: 'chunk-vendors',
            test: /[\\/]node_modules[\\/]/,
            priority: 10,
            chunks: 'initial',
            // 只打包node_modules中被引用超过1次的模块
            minChunks: 1,
            // 最小大小30KB
            minSize: 30000
          },
          // 提取公共组件
          common: {
            name: 'chunk-common',
            minChunks: 2,
            priority: 5,
            chunks: 'initial',
            reuseExistingChunk: true,
            minSize: 20000
          },
          // 提取UI库
          elementUI: {
            name: 'chunk-elementUI',
            test: /[\\/]node_modules[\\/]element-ui[\\/]/,
            priority: 20,
            chunks: 'all'
          }
        }
      },
      // 最小化运行时代码
      runtimeChunk: 'single',
      // 启用模块连接
      concatenateModules: true
    },
    // 性能配置
    performance: {
      hints: process.env.NODE_ENV === 'production' ? 'warning' : false,
      // 入口文件大小警告阈值 (单位 bytes)
      maxEntrypointSize: 5242880, // 5MB
      // 生成的单个文件大小警告阈值
      maxAssetSize: 5242880, // 5MB
      // 只给出 js 和 css 文件的性能警告
      assetFilter: function(assetFilename) {
        return assetFilename.endsWith('.js') || assetFilename.endsWith('.css');
      }
    },
    // 解析配置
    resolve: {
      extensions: ['.js', '.vue', '.json'],
      alias: {
        '@': resolve('src'),
        '@assets': resolve('src/assets'),
        '@components': resolve('src/components'),
        '@views': resolve('src/views'),
        '@utils': resolve('src/utils'),
        '@api': resolve('src/api'),
        '@store': resolve('src/store')
      },
      // 缓存模块解析结果
      cacheWithContext: false
    },
    // 缓存webpack构建
    cache: {
      type: 'filesystem',
      buildDependencies: {
        config: [__filename]
      }
    },
    // 开发环境下的devtool
    devtool: process.env.NODE_ENV === 'development' ? 'eval-cheap-module-source-map' : false
  },
  
  // 链式webpack配置
  chainWebpack: config => {
    // 移除prefetch和preload插件以减少初始加载的资源
    config.plugins.delete('prefetch');
    config.plugins.delete('preload');
    
    // 优化图片处理
    config.module
      .rule('images')
      .use('url-loader')
      .loader('url-loader')
      .tap(options => {
        // 小于10KB的图片转为base64
        options.limit = 10240;
        options.fallback.options.name = 'static/img/[name].[hash:8].[ext]';
        return options;
      });
    
    // 优化SVG处理
    config.module
      .rule('svg')
      .exclude.add(resolve('src/icons'))
      .end();
    
    config.module
      .rule('icons')
      .test(/\.svg$/)
      .include.add(resolve('src/icons'))
      .end()
      .use('svg-sprite-loader')
      .loader('svg-sprite-loader')
      .options({
        symbolId: 'icon-[name]'
      });
    
    // CSS优化
    config.module
      .rule('css')
      .oneOf('vue')
      .use('px2rem-loader')
      .loader('px2rem-loader')
      .before('postcss-loader')
      .options({
        remUnit: 16,
        remPrecision: 8
      })
      .end();
    
    // 代码压缩
    if (process.env.NODE_ENV === 'production') {
      // CSS压缩
      config.plugin('optimize-css')
        .use(require('optimize-css-assets-webpack-plugin'), [{
          assetNameRegExp: /\.css$/g,
          cssProcessor: require('cssnano'),
          cssProcessorOptions: {
            safe: true,
            autoprefixer: false,
            discardComments: { removeAll: true }
          }
        }]);
      
      // JS压缩
      config.optimization.minimizer('terser')
        .tap(args => {
          args[0].terserOptions.compress.drop_console = true;
          args[0].terserOptions.compress.drop_debugger = true;
          return args;
        });
    }
    
    // 配置CDN
    if (process.env.NODE_ENV === 'production') {
      config.set('externals', {
        'vue': 'Vue',
        'vuex': 'Vuex',
        'vue-router': 'VueRouter',
        'axios': 'axios',
        'element-ui': 'ELEMENT',
        'echarts': 'echarts'
      });
    }
    
    // 添加编译进度条
    config.plugin('progress')
      .use(require('progress-bar-webpack-plugin'), [{
        format: '  build [:bar] :percent (:elapsed seconds)',
        clear: false
      }]);
    
    // 配置构建分析
    if (process.env.ANALYZE === 'true') {
      config.plugin('webpack-bundle-analyzer')
        .use(require('webpack-bundle-analyzer').BundleAnalyzerPlugin, [{
          analyzerPort: 8888
        }]);
    }
    
    // 优化Tree Shaking
    config.optimization.usedExports(true);
    
    // 配置Webpack持久化缓存
    config.cache(
      {
        type: 'filesystem',
        cacheDirectory: path.resolve(__dirname, '.temp_cache'),
        store: 'pack',
        buildDependencies: {
          config: [__filename]
        }
      }
    );
  },
  
  // CSS相关配置
  css: {
    // 启用CSS modules
    requireModuleExtension: true,
    // 是否使用css分离插件
    extract: process.env.NODE_ENV === 'production',
    // 是否为CSS开启source map
    sourceMap: false,
    // css预设器配置项
    loaderOptions: {
      css: {
        // 这里的选项会传递给 css-loader
        url: false
      },
      scss: {
        // 这里的选项会传递给 sass-loader
        prependData: `@import "@/styles/variables.scss";`
      },
      less: {
        // Element UI 的主题定制
        lessOptions: {
          modifyVars: {
            'primary-color': '#1890ff',
            'success-color': '#52c41a',
            'warning-color': '#faad14',
            'error-color': '#f5222d',
            'text-color': '#333333',
            'border-radius-base': '4px'
          },
          javascriptEnabled: true
        }
      }
    }
  }
};

// 辅助函数：解析路径
function resolve(dir) {
  const path = require('path');
  return path.join(__dirname, dir);
}