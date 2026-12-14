@echo off
chcp 65001 >nul
rem 一鍵在 SketchUp 中建立「配置1」模型並自動存成 tcivs_配置1.skp（與本檔同資料夾）
rem 需求：Windows 已安裝 SketchUp 2020.1 以上；本檔、tcivs_配置1.rb、配置1_底圖.png 放在同一資料夾
set "SU="
for /d %%D in ("%ProgramFiles%\SketchUp\SketchUp 20*") do if exist "%%D\SketchUp.exe" set "SU=%%D\SketchUp.exe"
if not defined SU (
  echo 找不到 SketchUp.exe，請手動開啟 SketchUp，在「視窗 ^> Ruby 主控台」輸入：
  echo load "%~dp0tcivs_配置1.rb"
  pause
  exit /b 1
)
echo 使用 %SU%
start "" "%SU%" -RubyStartup "%~dp0tcivs_配置1.rb"
