"""ccrule_check — ハーネス基盤が実際に機能しているかを検査するツール。

3種類の検査を提供する:
  static   … リポを静的に監査(hook配線・最重要ルールのインライン化・テンプレSoTドリフト)
  reads    … セッション transcript を解析し「編集前に必須ドキュメントが Read されたか」を検証
  hooks    … hook スクリプトに入力を流し block/reminder/allow を動的検証
"""

__version__ = "0.1.0"
