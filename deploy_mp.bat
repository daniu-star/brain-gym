@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ========================================================
echo   健脑房 · 微信小程序一键上传工具 (miniprogram-ci)
echo ========================================================
echo.
if not exist "tools\mp-deploy\node_modules\miniprogram-ci" (
  echo [1] 正在安装 miniprogram-ci ...
  pushd tools\mp-deploy
  call npm install --no-audit --no-fund
  popd
)

if not exist ".secrets" mkdir ".secrets"
dir /b ".secrets\private.wx*.key" >nul 2>&1
if errorlevel 1 (
  echo 未检测到密钥文件：.secrets\private.^<AppID^>.key
  echo.
  echo 请先登录 https://mp.weixin.qq.com -^> 开发管理 -^> 开发设置 -^> 小程序代码上传
  echo 生成并下载 private.^<你的AppID^>.key，放到以下目录后重新双击本脚本：
  echo   %cd%\.secrets\
  echo.
  echo 同时确保该页面中「IP 白名单」已关闭，或已添加本机公网 IP。
  pause
  exit /b 1
)

echo [2] 已检测到密钥，开始执行预检并上传体验版代码...
node tools\mp-deploy\deploy_mp.mjs --mode upload --version 1.0.0 --desc "健脑房首版发布"
if errorlevel 1 (
  echo.
  echo 上传失败，请查看上方报错信息。
  pause
  exit /b 1
)

echo.
echo [3] 同步生成真机扫码预览二维码...
node tools\mp-deploy\deploy_mp.mjs --mode preview
if exist ".secrets\mp-preview.png" (
  start "" ".secrets\mp-preview.png"
)
echo.
echo 全部完成！请登录 https://mp.weixin.qq.com -^> 版本管理 设为体验版或提交审核。
pause
