# 京阪バス電光掲示板

ODPT（公共交通オープンデータセンター）APIを使用して、京阪バスの長尾駅行きと樟葉駅行きのバス情報を表示するWebアプリケーションです。

## 機能

- リアルタイムバス情報の取得（ODPT API）
- バス時刻表からの次発バス時刻の表示
- Chromebook全画面対応の電光掲示板風UI
- 自動更新（1秒ごと）

## セットアップ

### 1. ODPT APIキーの取得

1. [公共交通オープンデータセンター開発者サイト](https://developer.odpt.org)にアクセス
2. ユーザー登録（無料）
3. APIキーを取得

### 2. 環境変数の設定

以下の環境変数を設定してください：

```bash
export ODPT_API_KEY="your_api_key_here"
export BUS_STOP_NAGAO="odpt.BusstopPole:KeihanBus.長尾駅前"  # 実際のバス停IDに置き換え
export BUS_STOP_KUZUHA="odpt.BusstopPole:KeihanBus.樟葉駅前"  # 実際のバス停IDに置き換え
export BUS_ROUTE_NAGAO="odpt.BusroutePattern:KeihanBus.長尾駅行"  # 実際の路線IDに置き換え
export BUS_ROUTE_KUZUHA="odpt.BusroutePattern:KeihanBus.樟葉駅行"  # 実際の路線IDに置き換え
```

### 3. バス停IDと路線IDの確認

ODPT APIのカタログサイト（https://ckan.odpt.org）で、京阪バスのバス停IDと路線IDを確認してください。

### 4. 依存関係のインストール

```bash
pip install -r requirements.txt
```

### 5. アプリケーションの起動

```bash
python app.py
```

ブラウザで `http://localhost:5000` にアクセスしてください。

## Renderでのデプロイ

1. Renderアカウントを作成
2. 新しいWebサービスを作成
3. GitHubリポジトリを接続
4. 環境変数を設定：
   - `ODPT_API_KEY`
   - `BUS_STOP_NAGAO`
   - `BUS_STOP_KUZUHA`
   - `BUS_ROUTE_NAGAO`
   - `BUS_ROUTE_KUZUHA`
5. デプロイ

## Chromebookでの全画面表示

1. ブラウザでアプリを開く
2. アドレスバーの右側の「全画面表示」アイコンをクリック
3. または、F11キーを押して全画面表示

## ファイル構成

```
bus_board/
├── app.py                 # Flaskアプリケーション（メイン）
├── templates/
│   └── index.html        # HTMLテンプレート
├── static/
│   ├── styles.css        # CSSスタイル
│   └── app.js            # JavaScript（自動更新）
├── requirements.txt      # Python依存関係
├── Procfile             # Render用プロセス定義
└── render.yaml          # Render設定ファイル
```

