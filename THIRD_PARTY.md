# 源码版依赖与许可

- 自有代码使用 [MIT](LICENSE)，详见[许可范围](许可范围.md)。不含游戏资源、用户项目库或第三方运行环境。
- ModelManager/package-lock.json 锁定管理器依赖。执行 npm ci 后，各依赖按其原许可使用。本目录未捆绑 node_modules。ModelManager/third_party 提供缺少许可文本的四项依赖所用的 [Fluent UI 图标](https://github.com/microsoft/fluentui-system-icons/blob/main/LICENSE)和 [Embla 8.6.0](https://github.com/davidjerleke/embla-carousel/blob/v8.6.0/LICENSE) 许可。
- [MinHook 1.3.4](ModelPlugin/vendor/minhook-1.3.4/LICENSE.txt) 保留作者与 HDE 的声明。模型插件构建需要 GCC、MinGW-w64 与 zlib。分发编译产物时应保留实际链接组件的适用声明和例外。0.9.27 的独立插件工具附相关文本。
- 通用加载器由 [engine_core](https://github.com/nsYW/engine_core) 提供，适用 GPL-3.0。它与模型插件独立构建。原版加载器、源码、许可和构建说明在独立插件工具中。源码版不捆绑任何 DLL。
- 分类目录、装备索引和映射表用于与游戏及其 Mod 互操作。它们不包含贴图和模型二进制。保留原始来源和版权。
