# PWA 图标生成说明

为了获得最佳的PWA体验，建议生成以下尺寸的PNG图标：

## 推荐图标尺寸

- `pwa-64x64.png` - 64x64 像素
- `pwa-128x128.png` - 128x128 像素
- `pwa-192x192.png` - 192x192 像素 (Android标准)
- `pwa-256x256.png` - 256x256 像素
- `pwa-384x384.png` - 384x384 像素
- `pwa-512x512.png` - 512x512 像素 (iOS推荐)

## 快速生成图标

你可以使用以下工具生成PWA图标：

1. **在线工具**：
   - https://realfavicongenerator.net/
   - https://www.pwabuilder.com/imagegenerator

2. **使用Node.js工具**：
   ```bash
   npm install -g pwa-asset-generator
   pwa-asset-generator your-icon.png icons/
   ```

## 图标设计建议

- 使用简单、清晰的图形
- 主色调使用 #409eff (Element Plus 蓝色)
- 确保在小尺寸下仍然清晰可辨
- 为 maskable 图标添加适当的安全区域
