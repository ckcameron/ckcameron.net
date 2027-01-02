"""Offline machine translation of deliberately public portfolio prose.

The shipped browser and guest read static, reviewed text catalogs: neither
contacts a translation provider or sends visitor text away. Model packages are
build-only, exact SHA-256 pinned; use the original English for authoritative
wording. Commands, URLs, paths, numbers and named technologies are preserved.
"""
from pathlib import Path
from html.parser import HTMLParser
import argparse,collections,hashlib,json,re,unicodedata,zipfile

ROOT=Path(__file__).resolve().parents[1]
LANGS=('de','ja','es')
MODELS=json.loads((ROOT/'data/translation-models.json').read_text())['models']
# These short UI labels are intentionally human-readable, not model guesses.
LABELS={
 # The privacy policy is manually translated to preserve the exact scope of the no-sale commitment.
 'No personal profiles or data sales':('Keine persönlichen Profile und kein Datenverkauf', '個人プロファイルの作成およびデータの販売は行いません', 'Sin perfiles personales ni venta de datos'),
 'CK Cameron Media, LLC does not collect or store personal visitor profiles, account records, or data for analytics, advertising or tracking. The site does not request names or contact details from ordinary visitors. We do not and will not sell any visitor data or personal information, including technical data.':('CK Cameron Media, LLC erhebt oder speichert keine persönlichen Besucherprofile, Kontodaten oder Daten für Analysen, Werbung oder Tracking. Die Website fragt gewöhnliche Besucher nicht nach Namen oder Kontaktdaten. Wir verkaufen keine Besucherdaten oder personenbezogenen Informationen, auch keine technischen Daten, und werden dies auch künftig nicht tun.', 'CK Cameron Media, LLC は、訪問者の個人プロファイルやアカウント情報、分析・広告・追跡を目的とするデータを収集または保存しません。このサイトは通常の訪問者に氏名や連絡先情報を求めません。技術的なデータを含め、訪問者のデータや個人情報を現在も将来も販売しません。', 'CK Cameron Media, LLC no recopila ni almacena perfiles personales de visitantes, registros de cuentas ni datos para análisis, publicidad o seguimiento. El sitio no solicita nombres ni datos de contacto a los visitantes habituales. No vendemos ni venderemos ningún dato de visitantes ni información personal, incluidos los datos técnicos.'),
 'Public data only':('Nur öffentliche Daten', '公開データのみ', 'Solo datos públicos'),
 'The portfolio displays public articles and explicitly public calendar entries. No private calendar, direct messages, tracking cookies, analytics, third-party scripts or secret tokens are included in the static pages. Links to external sites and email correspondence are separate from this website.':('Das Portfolio zeigt öffentliche Artikel und ausdrücklich öffentliche Kalendereinträge. Die statischen Seiten enthalten keine privaten Kalender, Direktnachrichten, Tracking-Cookies, Analysedienste, Skripte Dritter oder geheimen Token. Links zu externen Websites und E-Mail-Korrespondenz sind von dieser Website getrennt.', 'このポートフォリオは公開記事と明示的に公開されたカレンダー項目を表示します。静的ページには非公開カレンダー、ダイレクトメッセージ、追跡用 Cookie、アクセス解析、第三者のスクリプト、秘密トークンは含まれません。外部サイトへのリンクや電子メールでのやり取りは、このウェブサイトとは別です。', 'El portafolio muestra artículos públicos y entradas de calendario expresamente públicas. Las páginas estáticas no incluyen calendarios privados, mensajes directos, cookies de seguimiento, análisis, scripts de terceros ni tokens secretos. Los enlaces a sitios externos y la correspondencia por correo electrónico son independientes de este sitio web.'),
 'Necessary security processing':('Notwendige Sicherheitsverarbeitung', 'セキュリティに必要な処理', 'Procesamiento de seguridad necesario'),
 "Operating and protecting the site requires processing connection IP addresses and request metadata. The site's security logging retains records of blocked requests for 14 days; these may contain IP addresses and request paths. Authorization, cookie and internal origin authentication headers and query strings are redacted. These limited technical records are used for site security, not visitor profiling or marketing.":('Für den Betrieb und Schutz der Website müssen IP-Adressen der Verbindungen und Metadaten der Anfragen verarbeitet werden. Die Sicherheitsprotokollierung der Website bewahrt Aufzeichnungen blockierter Anfragen 14 Tage lang auf; sie können IP-Adressen und Anfragepfade enthalten. Autorisierungs-, Cookie- und interne Origin-Authentifizierungsheader sowie Abfragezeichenfolgen werden geschwärzt. Diese begrenzten technischen Aufzeichnungen dienen der Sicherheit der Website, nicht der Besucherprofilierung oder dem Marketing.', 'サイトの運営と保護には、接続元 IP アドレスとリクエストのメタデータの処理が必要です。サイトのセキュリティログにはブロックしたリクエストの記録が 14 日間保存され、IP アドレスとリクエストパスが含まれる場合があります。Authorization、Cookie、内部オリジン認証ヘッダーおよびクエリ文字列はマスキングされます。これらの限定的な技術記録はサイトのセキュリティのために使用され、訪問者のプロファイリングやマーケティングには使用されません。', 'El funcionamiento y la protección del sitio requieren procesar las direcciones IP de conexión y los metadatos de las solicitudes. Los registros de seguridad del sitio conservan los datos de solicitudes bloqueadas durante 14 días; pueden contener direcciones IP y rutas de solicitudes. Se ocultan las cabeceras de autorización, de cookies y de autenticación interna del origen, así como las cadenas de consulta. Estos registros técnicos limitados se usan para la seguridad del sitio, no para crear perfiles de visitantes ni para marketing.'),
 'Temporary and local sessions':('Temporäre und lokale Sitzungen', '一時的なセッションとローカルセッション', 'Sesiones temporales y locales'),
 'The Zsh guest runs in your browser with RAM-only state and no network adapter or shared host filesystem. Browser features that use connection information return only the public-facing connection IP already observed by the site, without additional diagnostic telemetry or caching; the normal security processing above still applies. Browser/device information and permitted location information are displayed locally without persistence. The optional hosted Kagi demonstration uses transient session credentials, operational state and data you explicitly submit during the session; temporary session data is removed during cleanup. Do not submit personal or sensitive information to the demonstration.':('Der Zsh-Gast läuft in Ihrem Browser ausschließlich im RAM, ohne Netzwerkadapter oder gemeinsam genutztes Host-Dateisystem. Browserfunktionen, die Verbindungsinformationen nutzen, geben nur die bereits von der Website erkannte öffentliche Verbindungs-IP zurück, ohne zusätzliche Diagnosetelemetrie oder Zwischenspeicherung; die zuvor beschriebene Sicherheitsverarbeitung gilt weiterhin. Browser- und Geräteinformationen sowie genehmigte Standortinformationen werden lokal ohne dauerhafte Speicherung angezeigt. Die optionale gehostete Kagi-Demonstration nutzt temporäre Sitzungsanmeldedaten, Betriebszustand und Daten, die Sie während der Sitzung ausdrücklich übermitteln; temporäre Sitzungsdaten werden bei der Bereinigung entfernt. Übermitteln Sie keine personenbezogenen oder sensiblen Informationen an die Demonstration.', 'Zsh ゲストはネットワークアダプターや共有ホストファイルシステムを持たず、RAM のみの状態でブラウザー内で動作します。接続情報を利用するブラウザー機能は、サイトがすでに認識した公開接続 IP アドレスのみを返し、追加の診断テレメトリーやキャッシュは行いません。上記の通常のセキュリティ処理は適用されます。ブラウザー・デバイス情報や許可された位置情報は、永続化せずローカルに表示されます。オプションのホスト型 Kagi デモは一時的なセッション認証情報、運用状態、セッション中に明示的に送信したデータを使用し、一時的なセッションデータはクリーンアップ時に削除されます。デモに個人情報や機密情報を送信しないでください。', 'El sistema invitado Zsh se ejecuta en el navegador con estado solo en RAM, sin adaptador de red ni sistema de archivos compartido con el anfitrión. Las funciones del navegador que usan información de conexión solo devuelven la IP pública de conexión ya observada por el sitio, sin telemetría de diagnóstico adicional ni almacenamiento en caché; sigue siendo aplicable el procesamiento de seguridad indicado arriba. La información del navegador, del dispositivo y de ubicación autorizada se muestra localmente sin persistencia. La demostración alojada opcional de Kagi usa credenciales de sesión transitorias, estado operativo y datos que envíe expresamente durante la sesión; los datos temporales de la sesión se eliminan durante la limpieza. No envíe información personal ni sensible a la demostración.'),
 'Organizations and community projects in which I have served:':('Organisationen und Gemeinschaftsprojekte, in denen ich tätig war:','私が活動した組織と地域プロジェクト：','Organizaciones y proyectos comunitarios en los que he colaborado:'),

 'Engineer, scientist, autistic, humanist, cat dad, idealist, sociologist, musician and lifelong troublemaker. Based in LA, originally from the People’s Republic of Portland, Oregon. I’ve also lived and worked in Japan.':('Ingenieur, Wissenschaftler, autistisch, Humanist, Katzenpapa, Idealist, Soziologe, Musiker und lebenslanger Unruhestifter. Lebt in LA, ursprünglich aus der Volksrepublik Portland, Oregon. Ich habe auch in Japan gelebt und gearbeitet.','エンジニア、科学者、自閉症者、ヒューマニスト、猫の父親、理想主義者、社会学者、音楽家、そして生涯のトラブルメーカー。LA 在住、オレゴン州ポートランド人民共和国出身。日本でも生活し、働いたことがあります。','Ingeniero, científico, autista, humanista, padre de gatos, idealista, sociólogo, músico y agitador de por vida. Vivo en LA, originario de la República Popular de Portland, Oregón. También he vivido y trabajado en Japón.'),

 'Interests and Hobbies':('Interessen und Hobbys','興味と趣味','Intereses y aficiones'),
 'Cats & Photographs':('Katzen und Fotos','猫と写真','Gatos y fotografías'),
 'My interests and hobbies.':('Meine Interessen und Hobbys.','私の興味と趣味。','Mis intereses y aficiones.'),

 'Leadership and Accomplishments':('Führung und Erfolge','リーダーシップと実績','Liderazgo y logros'),
 'Organizations I have worked for or with':('Organisationen, für und mit denen ich gearbeitet habe','勤務・協業した組織','Organizaciones para las que he trabajado o con las que he colaborado'),
 'Professional strengths':('Berufliche Stärken','専門的な強み','Fortalezas profesionales'),
 'Technologies & skills':('Technologien und Fähigkeiten','技術とスキル','Tecnologías y competencias'),
 'Education':('Ausbildung','学歴','Educación'),
 'Tailored resumes':('Spezialisierte Lebensläufe','職種別の履歴書','Currículos especializados'),
 'Professional experience (most recent first):':('Berufserfahrung (neueste zuerst):','職歴（新しい順）：','Experiencia profesional (más reciente primero):'),
 'Available directly on the Career page.':('Direkt auf der Karriereseite verfügbar.','キャリアページで直接閲覧できます。','Disponible directamente en la página de trayectoria profesional.'),
 'Selected major accomplishments and projects.':('Ausgewählte wichtige Erfolge und Projekte.','主な実績とプロジェクトの抜粋。','Selección de logros y proyectos destacados.'),

 'GPU computing (CUDA and OpenCL)':('GPU-Computing (CUDA und OpenCL)', 'GPU コンピューティング（CUDA と OpenCL）', 'Computación en GPU (CUDA y OpenCL)'),
 'Nov 2022 – Present':('Nov. 2022 – heute', '2022年11月～現在', 'nov 2022 – actualidad'),
 'Career / Nov 2022 – Present':('Karriere / Nov. 2022 – heute', '職歴 / 2022年11月～現在', 'Trayectoria profesional / nov 2022 – actualidad'),
 'Jul 2017 – Oct 2022':('Juli 2017 – Okt. 2022', '2017年7月～2022年10月', 'jul 2017 – oct 2022'),
 'Career / Jul 2017 – Oct 2022':('Karriere / Juli 2017 – Okt. 2022', '職歴 / 2017年7月～2022年10月', 'Trayectoria profesional / jul 2017 – oct 2022'),
 'FEATURED: Kagi Object Store':('IM FOKUS: Kagi Object Store', '注目のプロジェクト：Kagi Object Store', 'DESTACADO: Kagi Object Store'),
 'Experimental distributed object storage written in Rust; not production-ready.':('Experimenteller verteilter Objektspeicher in Rust; nicht produktionsreif.', 'Rust で書かれた実験的な分散オブジェクトストレージ。本番運用向けではありません。', 'Almacenamiento de objetos distribuido experimental escrito en Rust; no está listo para producción.'),
 'Deterministic 60-bit planned keyspace across failure domains; Raft commits authoritative metadata.':('Deterministisch geplanter 60-Bit-Schlüsselraum über Ausfalldomänen hinweg; Raft bestätigt maßgebliche Metadaten.', '障害ドメインをまたぐ決定論的な 60 ビットの計画キー空間。Raft が権威あるメタデータをコミットします。', 'Espacio de claves determinista planificado de 60 bits entre dominios de fallo; Raft confirma los metadatos autoritativos.'),
 'Replication or erasure coding protects fragments; object, namespace and virtual block interfaces share the underlying store.':('Replikation oder Erasure Coding schützt Fragmente; Objekt-, Namensraum- und virtuelle Blockschnittstellen nutzen denselben Speicher.', 'レプリケーションまたはイレイジャーコーディングでフラグメントを保護し、オブジェクト、名前空間、仮想ブロックインターフェースは基盤ストアを共有します。', 'La replicación o codificación de borrado protege los fragmentos; las interfaces de objetos, espacio de nombres y bloques virtuales comparten el almacén subyacente.'),
 'S3-compatible interfaces, a Monte Carlo placement and durability planner, CPU/CUDA acceleration paths, lifecycle and immutability controls, and an embedded operations console.':('S3-kompatible Schnittstellen, ein Monte-Carlo-Platzierungs- und Haltbarkeitsplaner, CPU/CUDA-Beschleunigungspfade, Lebenszyklus- und Unveränderlichkeitskontrollen sowie eine integrierte Betriebskonsole.', 'S3 互換インターフェース、モンテカルロ配置・耐久性プランナー、CPU/CUDA アクセラレーション経路、ライフサイクルと不変性の制御、組み込み運用コンソール。', 'Interfaces compatibles con S3, planificador Monte Carlo de colocación y durabilidad, vías de aceleración CPU/CUDA, controles de ciclo de vida e inmutabilidad y consola de operaciones integrada.'),
 'The repository documents implementation status, design constraints, authenticated demo I/O, recovery tests and measured lab workloads.':('Das Repository dokumentiert Implementierungsstatus, Designgrenzen, authentifizierte Demo-I/O, Wiederherstellungstests und gemessene Labor-Workloads.', 'リポジトリには実装状況、設計上の制約、認証済みデモ I/O、復旧テスト、計測済みラボワークロードが記載されています。', 'El repositorio documenta el estado de implementación, restricciones de diseño, E/S autenticada de demostración, pruebas de recuperación y cargas de laboratorio medidas.'),
 'Run kagi-demo up (or kagi demo) to request a separately hosted real temporary cluster. Browser confirmation and service availability are required.':('Mit kagi-demo up (oder kagi demo) fordern Sie einen separat gehosteten echten temporären Cluster an. Browserbestätigung und Dienstverfügbarkeit sind erforderlich.', 'kagi-demo up（または kagi demo）で別途ホストされる実際の一時クラスターをリクエストできます。ブラウザーでの確認とサービスの可用性が必要です。', 'Ejecute kagi-demo up (o kagi demo) para solicitar un clúster real temporal alojado por separado. Se requiere confirmación en el navegador y disponibilidad del servicio.'),
 'Use kagi-demo status, kagi-demo down, and man kagi-demo. The native visitor guest remains offline; kagi sim start is an explicitly labelled simulation.':('Verwenden Sie kagi-demo status, kagi-demo down und man kagi-demo. Der native Besucher-Gast bleibt offline; kagi sim start ist eine ausdrücklich gekennzeichnete Simulation.', 'kagi-demo status、kagi-demo down、man kagi-demo を使用します。ネイティブのビジターゲストはオフラインのままです。kagi sim start は明示的にシミュレーションと表示されます。', 'Use kagi-demo status, kagi-demo down y man kagi-demo. El invitado nativo permanece sin conexión; kagi sim start es una simulación identificada explícitamente.'),
 'Use kagi-demo status, kagi-tools, kagi-sample list, kagi-sample put sample-1024.txt, kagi-demo nodes, and kagi-demo down. Sample objects of 64 to 2048 bytes are in /opt/kagi/samples. Full upstream host/build utilities are source and manuals only in this offline visitor guest; kagi sim start is an explicitly labelled simulation.':('Verwenden Sie kagi-demo status, kagi-tools, kagi-sample list, kagi-sample put sample-1024.txt, kagi-demo nodes und kagi-demo down. Beispielobjekte mit 64 bis 2048 Byte liegen in /opt/kagi/samples. Upstream-Host- und Build-Werkzeuge sind im Offline-Gast nur als Quellcode und Handbücher vorhanden; kagi sim start ist eine ausdrücklich gekennzeichnete Simulation.', 'kagi-demo status、kagi-tools、kagi-sample list、kagi-sample put sample-1024.txt、kagi-demo nodes、kagi-demo down を使用します。64～2048 バイトのサンプルオブジェクトは /opt/kagi/samples にあります。アップストリームのホスト・ビルドツールはオフラインゲストではソースとマニュアルのみです。kagi sim start は明示的にシミュレーションと表示されます。', 'Use kagi-demo status, kagi-tools, kagi-sample list, kagi-sample put sample-1024.txt, kagi-demo nodes y kagi-demo down. Los objetos de ejemplo de 64 a 2048 bytes están en /opt/kagi/samples. Las herramientas completas de compilación y administración de upstream solo están disponibles como fuentes y manuales en el invitado sin conexión; kagi sim start es una simulación identificada explícitamente.'),
 'Visitor limits: 4 simultaneous sessions, 24 admissions per UTC day; 30-minute absolute lease, 90-second inactivity lease, 24 commands per session. Never submit sensitive data.':('Besucherlimits: 4 gleichzeitige Sitzungen, 24 Zulassungen pro UTC-Tag; absolute Laufzeit 30 Minuten, Inaktivitätsgrenze 90 Sekunden, 24 Befehle pro Sitzung. Keine sensiblen Daten übermitteln.', 'ビジター制限：同時 4 セッション、UTC 日ごとに 24 件の受付、絶対有効時間 30 分、非アクティブ有効時間 90 秒、各セッション 24 コマンド。機密情報を送信しないでください。', 'Límites de visitantes: 4 sesiones simultáneas, 24 admisiones por día UTC; duración absoluta de 30 minutos, límite de inactividad de 90 segundos, 24 comandos por sesión. Nunca envíe datos confidenciales.'),
 'Public projects':('Öffentliche Projekte', '公開プロジェクト', 'Proyectos públicos'),
 'Kagi GitHub repository':('Kagi-GitHub-Repository', 'Kagi GitHub リポジトリ', 'Repositorio GitHub de Kagi'),
 'Source and documentation ↗':('Quellcode und Dokumentation ↗', 'ソースとドキュメント ↗', 'Código fuente y documentación ↗'),
 'Architecture documentation':('Architekturdokumentation', 'アーキテクチャドキュメント', 'Documentación de arquitectura'),
 'Current architecture and deployment documentation live in the portfolio GitHub repository.':('Die aktuelle Architektur- und Bereitstellungsdokumentation befindet sich im GitHub-Repository des Portfolios.', '現在のアーキテクチャとデプロイのドキュメントはポートフォリオの GitHub リポジトリにあります。', 'La documentación actual de arquitectura y despliegue está en el repositorio GitHub del portafolio.'),
 'Portfolio architecture on GitHub ↗':('Portfolio-Architektur auf GitHub ↗', 'GitHub のポートフォリオアーキテクチャ ↗', 'Arquitectura del portafolio en GitHub ↗'),
 'Deployment documentation on GitHub ↗':('Bereitstellungsdokumentation auf GitHub ↗', 'GitHub のデプロイドキュメント ↗', 'Documentación de despliegue en GitHub ↗'),
 'Kagi architecture on GitHub ↗':('Kagi-Architektur auf GitHub ↗', 'GitHub の Kagi アーキテクチャ ↗', 'Arquitectura de Kagi en GitHub ↗'),
 'Project links are now directly under Development.':('Projektlinks befinden sich jetzt direkt unter Entwicklung.', 'プロジェクトへのリンクは開発の直下にあります。', 'Los enlaces a proyectos están ahora directamente en Desarrollo.'),
 'Kagi Object Store':('Kagi Object Store', 'Kagi Object Store', 'Kagi Object Store'),
 'Python Blocklists':('Python Blocklists', 'Python Blocklists', 'Python Blocklists'),
 'Spamalot':('Spamalot', 'Spamalot', 'Spamalot'),
 'XNUBSD':('XNUBSD', 'XNUBSD', 'XNUBSD'),
 'ckcameron.net':('ckcameron.net', 'ckcameron.net', 'ckcameron.net'),
 'Kagi demo':('Kagi-Demo', 'Kagi デモ', 'Demostración de Kagi'),
 'Explore the Kagi Object Store visitor demo.':('Entdecken Sie die Besucherdemo des Kagi Object Store.', 'Kagi Object Store のビジター向けデモを試してください。', 'Explore la demostración para visitantes de Kagi Object Store.'),
 'Run kagi-demo up (or kagi demo) to request a separately hosted temporary demonstration cluster. Browser confirmation and service availability are required.':('Mit kagi-demo up (oder kagi demo) fordern Sie einen separat gehosteten temporären Demo-Cluster an. Browserbestätigung und Dienstverfügbarkeit sind erforderlich.', 'kagi-demo up（または kagi demo）で別途ホストされる一時デモクラスターをリクエストできます。ブラウザーでの確認とサービスの可用性が必要です。', 'Ejecute kagi-demo up (o kagi demo) para solicitar un clúster de demostración temporal alojado por separado. Se requiere confirmación en el navegador y disponibilidad del servicio.'),
 'Use kagi-demo status to check the admitted cluster and kagi-demo down to request teardown.':('Mit kagi-demo status prüfen Sie den zugelassenen Cluster; kagi-demo down fordert dessen Abbau an.', 'kagi-demo status で承認されたクラスターを確認し、kagi-demo down で終了をリクエストします。', 'Use kagi-demo status para comprobar el clúster admitido y kagi-demo down para solicitar su cierre.'),
 'Read man kagi, man kagi-demo and man kagi-config for the native manuals. The offline guest contains source and documentation, not a cluster daemon.':('Lesen Sie man kagi, man kagi-demo und man kagi-config für die nativen Handbücher. Der Offline-Gast enthält Quellcode und Dokumentation, keinen Cluster-Daemon.', 'ネイティブマニュアルは man kagi、man kagi-demo、man kagi-config を参照してください。オフラインゲストにあるのはソースとドキュメントであり、クラスターのデーモンではありません。', 'Consulte man kagi, man kagi-demo y man kagi-config para los manuales nativos. El invitado sin conexión contiene código fuente y documentación, no un demonio de clúster.'),
 'Use kagi sim start for the explicitly labelled simulation.':('Mit kagi sim start starten Sie die ausdrücklich gekennzeichnete Simulation.', '明示的にラベル付けされたシミュレーションには kagi sim start を使用します。', 'Use kagi sim start para la simulación identificada explícitamente.'),
 'Type help or man portfolio for native commands and navigation.':('Mit help oder man portfolio erhalten Sie Hilfe zu nativen Befehlen und Navigation.', 'ネイティブコマンドとナビゲーションについては help または man portfolio を入力してください。', 'Escriba help o man portfolio para consultar los comandos nativos y la navegación.'),
 'Browser Zsh: source and attribution':('Browser-Zsh: Quellcode und Quellenangaben', 'ブラウザー版 Zsh：ソースと出典', 'Zsh en el navegador: código fuente y atribución'),
 'Browser Zsh source and attribution | CK Cameron':('Browser-Zsh: Quellcode und Quellenangaben | CK Cameron', 'ブラウザー版 Zsh：ソースと出典 | CK Cameron', 'Código fuente y atribución de Zsh en el navegador | CK Cameron'),
 'Complete corresponding source':('Vollständiger korrespondierender Quellcode', '完全な対応ソースコード', 'Código fuente correspondiente completo'),
 'Download complete guest source (tar)':('Vollständigen Gast-Quellcode herunterladen (tar)', '完全なゲストのソースコードをダウンロード (tar)', 'Descargar código fuente completo del invitado (tar)'),
 'Exact upstream source archives and packaging patches, configurations and guest assembly scripts; this large separate bundle is never downloaded automatically at guest startup.':('Exakte Upstream-Quellcodearchive, Paketierungspatches, Konfigurationen und Skripte zum Erstellen des Gastsystems; dieses große separate Paket wird beim Gaststart niemals automatisch heruntergeladen.', '正確なアップストリームのソースアーカイブ、パッケージ用のパッチ、設定、ゲスト構築スクリプト。この大きな別個のバンドルはゲスト起動時に自動ダウンロードされません。', 'Archivos fuente originales exactos, parches de empaquetado, configuraciones y scripts de creación del invitado; este gran paquete separado nunca se descarga automáticamente al iniciar el invitado.'),
 'The automatically launched console runs genuine upstream Zsh with Oh My Zsh, Powerlevel10k, native ZLE plugins and The Fuck in an offline local Linux guest. Third-party software retains its own licenses.':('Die automatisch gestartete Konsole führt echtes Upstream-Zsh mit Oh My Zsh, Powerlevel10k, nativen ZLE-Plugins und The Fuck in einem lokalen Offline-Linux-Gast aus. Drittanbietersoftware behält ihre eigenen Lizenzen.', '自動起動するコンソールでは、オフラインのローカル Linux ゲストで、本物のアップストリーム Zsh、Oh My Zsh、Powerlevel10k、ネイティブ ZLE プラグイン、The Fuck が動作します。第三者のソフトウェアにはそれぞれのライセンスが適用されます。', 'La consola que se inicia automáticamente ejecuta Zsh original con Oh My Zsh, Powerlevel10k, complementos ZLE nativos y The Fuck en un invitado Linux local sin conexión. El software de terceros conserva sus propias licencias.'),
 'Archive checksum and size':('Archiv-Prüfsumme und Größe', 'アーカイブのチェックサムとサイズ', 'Suma de comprobación y tamaño del archivo'),
 'Pinned runtime inputs and license details':('Festgelegte Laufzeit-Eingaben und Lizenzdetails', '固定されたランタイム入力とライセンス詳細', 'Entradas de ejecución fijadas y detalles de licencias'),
 'Portfolio source and deployment recipes':('Portfolio-Quellcode und Bereitstellungsanleitungen', 'ポートフォリオのソースコードとデプロイ手順', 'Código fuente del portafolio e instrucciones de despliegue'),
 'Upstream license and source credits':('Upstream-Lizenzen und Quellenangaben', 'アップストリームのライセンスと出典', 'Licencias y créditos de fuentes originales'),
 'Exact prompt and plugin upstream source pins':('Exakte Upstream-Quellcodeversionen von Prompt und Plugins', 'プロンプトとプラグインの正確なアップストリームソース固定情報', 'Versiones exactas de las fuentes originales del prompt y los complementos'),
 'Verified ramdisk part plan':('Verifizierter Plan der RAM-Disk-Teile', '検証済み RAM ディスク分割情報', 'Plan verificado de partes del disco RAM'),
 'previous corresponding source':('früherer korrespondierender Quellcode', '以前の対応ソースコード', 'código fuente correspondiente anterior'),
 'Return to terminal':('Zurück zum Terminal', 'ターミナルに戻る', 'Volver al terminal'),
 'No endorsement is implied.':('Eine Befürwortung ist nicht impliziert.', '推奨を意味するものではありません。', 'No implica respaldo alguno.'),
 'Local public Git worktrees':('Lokale öffentliche Git-Arbeitsbäume', 'ローカルの公開 Git ワークツリー', 'Árboles de trabajo Git públicos locales'),
 'Development':('Entwicklung','開発','Desarrollo'),
 'Career':('Karriere','キャリア','Trayectoria profesional'),
 'Professional experience':('Berufserfahrung','職務経験','Experiencia profesional'),
 'Curriculum vitae':('Lebenslauf','職務経歴書','Currículum vitae'),
 'Engineering leadership':('Technische Führung','エンジニアリングリーダーシップ','Liderazgo de ingeniería'),
 'Engineering leadership / architecture':('Technische Führung und Architektur','エンジニアリングリーダーシップ / アーキテクチャ','Liderazgo y arquitectura de ingeniería'),
 'National laboratory storage':('Speichersysteme für nationale Forschungslabore','国立研究所向けストレージ','Almacenamiento de laboratorios nacionales'),
 'National laboratory storage systems':('Speichersysteme für nationale Forschungslabore','国立研究所向けストレージシステム','Sistemas de almacenamiento de laboratorios nacionales'),
 'Smallest team led':('Kleinstes geführtes Team','率いた最小チームの人数','Equipo más pequeño dirigido'),
 'Nearly 200':('Fast 200','約200','Casi 200'),
 'Department built with CTO':('Mit dem CTO aufgebauter Fachbereich','CTOと構築した部門の規模','Departamento creado junto al CTO'),
 'Engineering managers reporting':('Direkt unterstellte Engineering-Manager','直属のエンジニアリングマネージャー','Gerentes de ingeniería a cargo directo'),
 'Engineering-manager direct reports':('Direkt unterstellte Engineering-Manager','直属のエンジニアリングマネージャー','Gerentes de ingeniería a cargo directo'),
 'Support resolution reduction':('Verkürzung der Support-Lösungszeit','サポート対応時間の短縮','Reducción del tiempo de resolución de soporte'),
 '18 years':('18 Jahre','18年','18 años'),
 '24 years':('24 Jahre','24年','24 años'),
 '15 years':('15 Jahre','15年','15 años'),
 '12 years':('12 Jahre','12年','12 años'),
 'Engineering leadership · Enterprise cloud architecture · Distributed systems. Select any position for responsibilities, results and systems.':('Technische Führung · Enterprise-Cloud-Architektur · Verteilte Systeme. Wählen Sie eine Position für Aufgaben, Ergebnisse und Systeme.','エンジニアリングリーダーシップ · エンタープライズクラウドアーキテクチャ · 分散システム。各職歴で担当業務、成果、システムを確認できます。','Liderazgo de ingeniería · Arquitectura empresarial en la nube · Sistemas distribuidos. Seleccione un puesto para conocer las responsabilidades, los resultados y los sistemas.'),
 'Software development':('Softwareentwicklung','ソフトウェア開発','Desarrollo de software'),
 'Project management & consulting':('Projektmanagement und Beratung','プロジェクト管理とコンサルティング','Gestión de proyectos y consultoría'),
 'Engineering leadership & management':('Technische Führung und Management','エンジニアリングリーダーシップと管理','Liderazgo y gestión de ingeniería'),
 'Engineering':('Ingenieurwesen','エンジニアリング','Ingeniería'),
 'Activism':('Aktivismus','社会活動','Activismo'),
 'Personal':('Persönliches','プライベート','Personal'),
 'Services Offered':('Dienstleistungen','提供サービス','Servicios ofrecidos'),
 'Calendar':('Kalender','カレンダー','Calendario'),
 'Blog':('Blog','ブログ','Blog'),
 'Repositories':('Repositorys','リポジトリ','Repositorios'),
 'Diagrams':('Diagramme','構成図','Diagramas'),
 'Templates':('Vorlagen','テンプレート','Plantillas'),
 'Site map':('Seitenübersicht','サイトマップ','Mapa del sitio'),
 '☰ Site map':('☰ Seitenübersicht','☰ サイトマップ','☰ Mapa del sitio'),
 'Site map / guest files':('Seitenübersicht / Gastdateien','サイトマップ / ゲストファイル','Mapa del sitio / archivos del invitado'),
 'Site map and guest files':('Seitenübersicht und Gastdateien','サイトマップとゲストファイル','Mapa del sitio y archivos del invitado'),
 'Close site map':('Seitenübersicht schließen','サイトマップを閉じる','Cerrar mapa del sitio'),
 'Skip to content':('Zum Inhalt springen','コンテンツへ移動','Saltar al contenido'),
 'Choose a cube face':('Würfelseite auswählen','キューブの面を選択','Seleccionar una cara del cubo'),
 'Portfolio navigation cube':('Portfolio-Navigationswürfel','ポートフォリオのナビゲーションキューブ','Cubo de navegación del portafolio'),
 'Accessible page':('Barrierefreie Seite','アクセシブルなページ','Página accesible'),
 'Source & licenses ↗':('Quellcode & Lizenzen ↗','ソースとライセンス ↗','Código fuente y licencias ↗'),
 'Loading Zsh guest…':('Zsh-Gastsystem wird geladen…','Zsh ゲストを読み込み中…','Cargando el sistema invitado Zsh…'),
 'Loading Zsh guest… Checking local downloads.':('Zsh-Gastsystem wird geladen… Lokale Downloads werden geprüft.', 'Zsh ゲストを読み込み中… ローカルのダウンロードを検証しています。', 'Cargando el sistema invitado Zsh… Verificando descargas locales.'),
 'Loading Zsh guest… Preparing the verified Linux filesystem.':('Zsh-Gastsystem wird geladen… Das verifizierte Linux-Dateisystem wird vorbereitet.', 'Zsh ゲストを読み込み中… 検証済みの Linux ファイルシステムを準備しています。', 'Cargando el sistema invitado Zsh… Preparando el sistema de archivos Linux verificado.'),
 'Loading Zsh guest… Starting the Linux emulator.':('Zsh-Gastsystem wird geladen… Der Linux-Emulator wird gestartet.', 'Zsh ゲストを読み込み中… Linux エミュレーターを起動しています。', 'Cargando el sistema invitado Zsh… Iniciando el emulador de Linux.'),
 'Loading Zsh guest… Linux is executing; slower devices may take several minutes.':('Zsh-Gastsystem wird geladen… Linux wird ausgeführt; langsamere Geräte benötigen möglicherweise mehrere Minuten.', 'Zsh ゲストを読み込み中… Linux を実行しています。低速な端末では数分かかることがあります。', 'Cargando el sistema invitado Zsh… Linux se está ejecutando; los dispositivos más lentos pueden tardar varios minutos.'),
 'Loading Zsh guest… Preparing the first native prompt.':('Zsh-Gastsystem wird geladen… Die erste native Eingabeaufforderung wird vorbereitet.', 'Zsh ゲストを読み込み中… 最初のネイティブプロンプトを準備しています。', 'Cargando el sistema invitado Zsh… Preparando el primer prompt nativo.'),
 'Loading Zsh guest… Paused while this tab is hidden.':('Zsh-Gastsystem wird geladen… Pausiert, solange dieser Tab ausgeblendet ist.', 'Zsh ゲストを読み込み中… このタブが非表示の間は一時停止します。', 'Cargando el sistema invitado Zsh… En pausa mientras esta pestaña esté oculta.'),
 'Start Zsh':('Zsh starten','Zsh を起動','Iniciar Zsh'),
 'Stop Zsh':('Zsh stoppen','Zsh を停止','Detener Zsh'),
 'REAL ZSH / OFFLINE VM':('ECHTE ZSH / OFFLINE-VM','実際の Zsh / オフライン VM','ZSH REAL / VM SIN CONEXIÓN'),
 'BOOTING ZSH':('ZSH STARTET','Zsh 起動中','INICIANDO ZSH'),
 'ZSH / DISCONNECTED':('ZSH / GETRENNT','Zsh / 未接続','ZSH / DESCONECTADO'),
 'Connect':('Kontakt','連絡先','Contacto'),
 'Privacy & attribution':('Datenschutz & Quellenangaben','プライバシーと出典','Privacidad y atribución'),
 'Languages, DSLs and formats I write in':('Programmiersprachen, DSLs und Formate','使用する言語・DSL・形式','Lenguajes, DSL y formatos que utilizo'),
 'Automatic translation':('Automatische Übersetzung','自動翻訳','Traducción automática'),
 'Automatic translation:':('Automatische Übersetzung:','自動翻訳:','Traducción automática:'),
 'Announcements, writing, and site updates. Most recent posts:':('Ankündigungen, Texte und Website-Updates. Neueste Beiträge:','お知らせ、記事、サイト更新情報。最新の投稿:','Anuncios, artículos y actualizaciones del sitio. Publicaciones recientes:'),
 'Navigation: /home/ckguest — six sibling tab directories':('Navigation: /home/ckguest — sechs gleichrangige Verzeichnisse','ナビゲーション: /home/ckguest — 同じ階層にある6つのタブディレクトリ','Navegación: /home/ckguest — seis directorios de pestañas al mismo nivel'),
 'CK Cameron subdirectories:':('CK Cameron – Unterverzeichnisse:','CK Cameron のサブディレクトリ:','Subdirectorios de CK Cameron:'),
 'My engineering interests include distributed storage, systems programming, cloud architecture, reliability, automation, AI/ML, cybersecurity, and open-source development.':('Meine technischen Interessen umfassen verteilte Speichersysteme, Systemprogrammierung, Cloud-Architektur, Zuverlässigkeit, Automatisierung, AI/ML, Cybersicherheit und Open-Source-Entwicklung.','分散ストレージ、システムプログラミング、クラウドアーキテクチャ、信頼性、オートメーション、AI/ML、サイバーセキュリティ、オープンソース開発に関心があります。','Mis intereses de ingeniería abarcan el almacenamiento distribuido, la programación de sistemas, la arquitectura en la nube, la fiabilidad, la automatización, AI/ML, la ciberseguridad y el desarrollo de código abierto.'),
 'Reproduce the portfolio environment: the public source and infrastructure bundle is a reviewable starting point for your own deployment.':('Portfolio-Umgebung reproduzieren: Das öffentliche Quellcode- und Infrastrukturpaket dient als überprüfbare Grundlage für eine eigene Bereitstellung.','ポートフォリオ環境の再現: 公開ソースコードとインフラストラクチャのバンドルを確認し、独自のデプロイに利用できます。','Reproducir el entorno del portafolio: el paquete público de código fuente e infraestructura es un punto de partida que se puede revisar para un despliegue propio.'),
 'View original English':('Englisches Original anzeigen','英語原文を表示','Ver original en inglés'),
 'Copy cd':('cd kopieren','cd をコピー','Copiar cd'),
 'Copy path':('Pfad kopieren','パスをコピー','Copiar ruta'),
 'Go to directory':('Zum Verzeichnis','ディレクトリへ移動','Ir al directorio'),
 'Open page ↗':('Seite öffnen ↗','ページを開く ↗','Abrir página ↗'),
 'Focus terminal keyboard':('Terminaltastatur fokussieren','端末のキーボードにフォーカス','Enfocar el teclado del terminal'),
 'Terminal output':('Terminalausgabe','端末出力','Salida del terminal'),
 'Type':('Eingabe','入力','Escribir'),
 'Typing':('Eingabe aktiv','入力中','Escribiendo'),
 'Object and distributed storage':('Objekt- und verteilter Speicher', 'オブジェクトストレージと分散ストレージ', 'Almacenamiento de objetos y distribuido'),
 'Data informatics and encoding':('Dateninformatik und Kodierung', 'データインフォマティクスと符号化', 'Informática y codificación de datos'),
 'AI/ML and inferential development':('KI/ML und Inferenzentwicklung', 'AI/ML と推論開発', 'IA/ML y desarrollo de inferencias'),
 'Cloud architecture':('Cloud-Architektur', 'クラウドアーキテクチャ', 'Arquitectura en la nube'),
 'LLMs and agentic operations':('LLMs und agentische Systeme', 'LLM とエージェント運用', 'LLM y operaciones agénticas'),
 'Configuration management systems':('Konfigurationsmanagement', '構成管理システム', 'Sistemas de gestión de configuración'),
 'Databases (SQL and NoSQL)':('Datenbanken (SQL und NoSQL)', 'データベース（SQL と NoSQL）', 'Bases de datos (SQL y NoSQL)'),
 'Compliance and standards':('Compliance und Standards', 'コンプライアンスと標準', 'Cumplimiento y estándares'),
 'Penetration testing and cybersecurity':('Penetrationstests und Cybersicherheit', '侵入テストとサイバーセキュリティ', 'Pruebas de penetración y ciberseguridad'),
 'Big data systems':('Big-Data-Systeme', 'ビッグデータシステム', 'Sistemas de macrodatos'),
 'Engineering planning':('Technische Planung', 'エンジニアリング計画', 'Planificación de ingeniería'),
 'Monitoring and incident management':('Monitoring und Incident Management', '監視とインシデント管理', 'Monitorización y gestión de incidentes'),
 'Software testing and quality engineering':('Softwaretests und Qualitätssicherung', 'ソフトウェアテストと品質工学', 'Pruebas de software e ingeniería de calidad'),
 'Heterogeneous and supercomputer systems':('Heterogene Systeme und Supercomputer', '異種混在システムとスーパーコンピュータ', 'Sistemas heterogéneos y supercomputación'),
 'Data architecture and science':('Datenarchitektur und Data Science', 'データアーキテクチャとデータサイエンス', 'Arquitectura y ciencia de datos'),
 'Project management':('Projektmanagement', 'プロジェクト管理', 'Gestión de proyectos'),
 'Network infrastructure':('Netzwerkinfrastruktur', 'ネットワークインフラ', 'Infraestructura de red'),
 'Agile development':('Agile Entwicklung', 'アジャイル開発', 'Desarrollo ágil'),
 'Site reliability engineering (SRE)':('Site Reliability Engineering (SRE)', 'サイト信頼性エンジニアリング（SRE）', 'Ingeniería de fiabilidad (SRE)'),
 'High availability and disaster recovery':('Hochverfügbarkeit und Disaster Recovery', '高可用性と災害復旧', 'Alta disponibilidad y recuperación ante desastres'),
 'Infrastructure as code and orchestration':('Infrastructure as Code und Orchestrierung', 'Infrastructure as Code とオーケストレーション', 'Infraestructura como código y orquestación'),
 'Containers and virtualization':('Container und Virtualisierung', 'コンテナと仮想化', 'Contenedores y virtualización'),
 'Performance and capacity engineering':('Performance- und Kapazitätsengineering', '性能と容量のエンジニアリング', 'Ingeniería de rendimiento y capacidad'),
 'Systems migrations and modernization':('Systemmigration und Modernisierung', 'システム移行とモダナイゼーション', 'Migración y modernización de sistemas'),
 'Systems programming and operating systems':('Systemprogrammierung und Betriebssysteme', 'システムプログラミングと OS', 'Programación de sistemas y sistemas operativos'),
 'API and service architecture':('API- und Servicearchitektur', 'API とサービスアーキテクチャ', 'Arquitectura de API y servicios'),
 'CI/CD and release engineering':('CI/CD und Release Engineering', 'CI/CD とリリースエンジニアリング', 'CI/CD e ingeniería de lanzamientos'),
 'Engineering leadership and organizational development':('Technische Führung und Organisationsentwicklung', 'エンジニアリングリーダーシップと組織開発', 'Liderazgo de ingeniería y desarrollo organizativo'),
 'Languages spoken':('Gesprochene Sprachen', '話せる言語', 'Idiomas hablados'),
 'Technical disciplines':('Technische Fachgebiete', '技術分野', 'Disciplinas técnicas'),
 'English: Native':('Englisch: Muttersprache', '英語：母語', 'Inglés: Nativo'),
 'Japanese: Professional proficiency':('Japanisch: Berufliche Sprachkompetenz', '日本語：ビジネスレベル', 'Japonés: Competencia profesional'),
 'German: Conversational':('Deutsch: Konversationsniveau', 'ドイツ語：日常会話', 'Alemán: Conversacional'),
 'Spanish: Conversational':('Spanisch: Konversationsniveau', 'スペイン語：日常会話', 'Español: Conversacional'),
 'Engineering: 18 years':('Engineering: 18 Jahre', 'エンジニアリング：18年', 'Ingeniería: 18 años'),
 'Software development: 24 years':('Softwareentwicklung: 24 Jahre', 'ソフトウェア開発：24年', 'Desarrollo de software: 24 años'),
 'Project management & consulting: 15 years':('Projektmanagement und Beratung: 15 Jahre', 'プロジェクト管理とコンサルティング：15年', 'Gestión de proyectos y consultoría: 15 años'),
 'Engineering leadership & management: 12 years':('Technische Führung und Management: 12 Jahre', '技術リーダーシップと管理：12年', 'Liderazgo y gestión de ingeniería: 12 años'),
 'Subdirectories:':('Unterverzeichnisse:','サブディレクトリ:','Subdirectorios:'),
 'usage:':('Aufruf:','使用方法:','uso:'),
}
PROFILE=json.loads((ROOT/'data/profile.json').read_text())
NAMES={PROFILE['name'],'CK Cameron','CK Cameron Media, LLC','CommonWealth Collective','CommonWealth Collective LA','Los Angeles','Portland State University','Portland','Powerlevel10k','Oh My Zsh','The Fuck','MesloLGS NF','Kagi Object Store','OpenPGP','GitHub','LinkedIn','Substack','Patreon','Discord','Zsh','Linux','Alpine Linux','CloudFront','CloudFormation','Route 53','DynamoDB','AWS','Amazon Web Services','Terraform','SysML','WebAssembly','WASM','Fargate','Free Geek','Noisebridge','Q Center','SMYRC','Git','BPF','AI/ML','S3','SRE','C/C++','PST/PDT','America/Los_Angeles','PST','PDT','SSH','TLS','HTTP','HTTPS','IPv4','IPv6','DNSSEC','Unicode','portfolio','shell','ZLE','ANSI','IPv6','S3'}
NAMES.update(row['company'] for row in PROFILE.get('career',[]));NAMES.update(row['name'] for row in PROFILE.get('projects',[]));NAMES.update(row['name'] for row in PROFILE.get('clients',[]));NAMES.update(row['name'] for row in PROFILE.get('advocacy',[]));NAMES.update(PROFILE.get('programming_languages',[]));NAMES.update({PROFILE['gpg']['fingerprint'],PROFILE['email'],PROFILE['public_phone'],PROFILE['public_identity_roles'],'Multi-EB'})
PROTECTED=re.compile(r'https?://[^\s<>]+|mailto:[^\s<>]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:~|/home|/opt|/bin|/usr|/srv|/etc|/sys|/proc)/[^\s,;]+|\b(?:git\s+(?:--no-pager\s+log\s+-1|status|ls-files(?:\s+--sparse)?)|kagi(?:-demo)?\s+(?:up|down|status|health|help|demo|sim\s+start)|cd\s+(?:~|/|"|\.)[^\s;,.!?]*|cat\s+(?:README\.txt|HELP\.txt)|open\s+[\w.-]+\.(?:svg|jpg\.url)|python3\s+[\w/.-]+|bash\s+[\w/.-]+|calendar\s+(?:YYYY-MM(?:\[-DD\])?|next|prev|today)|stty\s+size)|\b[\d]+(?:[.,:–-][\d]+)*(?:%|[A-Za-z]{0,3})\b|\b(?:'+ '|'.join(re.escape(x) for x in sorted(NAMES,key=lambda x:(-len(x),x)))+r')\b|\b[A-Z][A-Z0-9_-]{2,}\b')
TOKEN=re.compile(r'ZXQ\d{4}QXZ')
def clean(s):return s.strip()
class TextCorpus(HTMLParser):
    """Collect semantic text and accessibility labels; never script or code."""
    def __init__(self):super().__init__(convert_charrefs=True);self.values=set();self.skip=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag in {'script','style','pre','code','svg','textarea'}:self.skip.append(tag)
        if not self.skip:
            for key in ('aria-label','alt','title'):
                if attrs.get(key):self.values.add(clean(attrs[key]))
    def handle_endtag(self,tag):
        if self.skip and self.skip[-1]==tag:self.skip.pop()
    def handle_data(self,text):
        if not self.skip and clean(text):self.values.add(clean(text))
def native_piece(line):
    """Keep actual directory names, identity and exact links untouched."""
    t=line.strip()
    if not t or set(t)=={'='} or t.startswith('http') or re.match(r'^(?:https?://|mailto:)',t):return None
    if ' — ' in t and line.startswith('  '):
        first,desc=t.split(' — ',1);return desc
    if t.startswith(('Public site: ','LinkedIn: https:','GitHub: https:','CommonWealth Collective: https:','Substack: https:','Patreon: https:','Public key: https:','GPG keygrip (last 8): ','Post-quantum OpenPGP key ID: ')):
        return None
    # Shell commands and verified identity lines stay verbatim.
    if t.startswith(('calendar YYYY-','Sr. Staff Engineer @','Owner @','OpenPGP:','Cloud provider skills:','chase@','Use ls to see directories; cd','  CK Cameron |')):return None
    if t=='(he/him/his)' or t=='Los Angeles, California':return None
    return t
def corpus():
    parser=TextCorpus()
    for page in sorted((ROOT/'site').glob('*.html')):parser.feed(page.read_text())
    parser.feed((ROOT/'site/assets/zsh/SOURCES.html').read_text())
    values=parser.values|set(LABELS)
    snapshot=json.loads((ROOT/'scripts/zsh/site-content.json').read_text())
    for text in [snapshot['startup'],*[record[field] for record in snapshot['directories'].values() for field in ('readme','preview')]]:
        values.update(piece for line in text.splitlines() if (piece:=native_piece(line)))
    return sorted(x for x in values if len(x)<=3000 and re.search('[A-Za-z]',x))
def native_cells(value):
    """Count generated printable terminal cells (combining marks are zero-width)."""
    return sum(0 if unicodedata.category(c) in {'Mn','Me'} else
               2 if unicodedata.east_asian_width(c) in {'W','F'} else 1
               for c in value)

def pipe_rows(items, *, columns=144, center=False):
    """Pack complete entries with pipes, without splitting a label or URL."""
    rows=[]
    row=''
    for item in items:
        candidate=row+' | '+item if row else item
        if native_cells(item)>columns:
            raise ValueError('Pipe-delimited entry exceeds width')
        if native_cells(candidate)>columns:
            rows.append(row);row=item
        else:row=candidate
    if row:rows.append(row)
    if center:rows=[' '*((columns-native_cells(line))//2)+line for line in rows]
    return '\n'.join(rows)

def wrap_native(text, *, columns=160):
    """Wrap authored text after localization, never raw interactive shell output.

    Keep existing indentation, blank lines, centered rows and all short lines.
    Latin/URL/code tokens stay indivisible; CJK uses natural character boundaries
    rather than treating an entire no-space Japanese sentence as a word.
    A nonbreaking token wider than the actual TTY is a build-time error rather
    than silently cutting a URL or technical identifier. All shipped data fits.
    """
    output=[]
    for line in text.splitlines():
        if native_cells(line)<=columns:
            output.append(line);continue
        indent=line[:len(line)-len(line.lstrip(' '))]
        current=indent
        # Preserve whitespace between intact tokens. CJK can break between
        # ideographs/kana; Latin, digits, URLs, hyphenated names and suffixes
        # remain a single token. Combining characters stay with their base.
        tokens=[]
        for token in re.findall(r' +|[^ ]+',line[len(indent):]):
            if token.startswith(' '):
                tokens.append(token);continue
            if not any(unicodedata.east_asian_width(c) in {'W','F'} and
                       (unicodedata.category(c).startswith('L') or c in '、。！？：；（）「」『』・') for c in token):
                tokens.append(token);continue
            run=''
            for c in token:
                if unicodedata.category(c) in {'Mn','Me'}:
                    if run:run+=c
                    elif tokens:tokens[-1]+=c
                    continue
                if unicodedata.east_asian_width(c) in {'W','F'} and (unicodedata.category(c).startswith('L') or c in '、。！？：；（）「」『』・'):
                    if run:tokens.append(run);run=''
                    if c in '、。！？：；）」』・' and tokens:tokens[-1]+=c
                    else:tokens.append(c)
                else:run+=c
            if run:tokens.append(run)
        pending=''
        for token in tokens:
            if token.startswith(' '):pending+=token;continue
            if native_cells(indent+token)>columns:
                raise ValueError('Unbreakable generated native token exceeds terminal width')
            if native_cells(current+pending+token)>columns and current!=indent:
                output.append(current.rstrip());current=indent+token
            else:current+=pending+token
            pending=''
        output.append(current.rstrip())
    return '\n'.join(output)+'\n'

def localize_native(text,catalog,*,heading=True):
    """Only translate approved catalog prose; preserve original paths/commands."""
    output=[]
    for i,line in enumerate(text.splitlines()):
        if heading and i<2 or not line.strip() or line.startswith('  CK Cameron |'):
            output.append(line);continue
        # These authored Career rows contain only exact known display labels,
        # never visitor commands. Localize entries individually without breaking
        # a category or losing the centered spoken-language alignment.
        entries=line.strip().split(' | ')
        spoken={name+': '+level for name,level in PROFILE['languages']}
        category=set(PROFILE.get('career_technology_categories',[]))
        experience={label+': '+years+' years' for label,years in PROFILE['experience_years']}
        if entries and any(all(item in group for item in entries) for group in (spoken,category,experience)):
            is_spoken=all(item in spoken for item in entries)
            translated=[catalog.get(item,item) for item in entries]
            output.extend(pipe_rows(translated,columns=160 if is_spoken or all(item in category for item in entries) else 144,center=is_spoken).splitlines())
            continue
        # Directory names and executable command syntax are literal.
        if line.startswith('  ') and ' — ' in line:
            label,desc=line.split(' — ',1)
            output.append(label+' — '+catalog.get(desc,desc));continue
        if line.startswith('Languages, DSLs and formats I write in:'):
            label,rest=line.split(':',1)
            output.append(catalog.get(label,label)+':'+rest);continue
        piece=native_piece(line)
        if piece is None or piece not in catalog:output.append(line);continue
        translated=catalog[piece]
        if translated.startswith('PORTFOLIO_') or any(unicodedata.category(c)[0]=='C' for c in translated):raise ValueError('Invalid native translation')
        output.append(line[:len(line)-len(line.lstrip())]+translated)
    return '\n'.join(output)+'\n'

def load_catalogs(root=ROOT):
    catalogs={}
    for lang in LANGS:
        data=json.loads((root/'site/assets/locales'/(lang+'.json')).read_text())
        if data['version']!=1 or data['language']!=lang or len(data['entries'])>6000:raise ValueError('Unexpected public translation catalog')
        catalogs[lang]=data['entries']
    return catalogs
def protect(text):
    parts=[]
    def put(m):
        token=f'ZXQ{len(parts):04d}QXZ';parts.append(m.group());return token
    return PROTECTED.sub(put,text),parts
def restore(text,parts):
    if collections.Counter(TOKEN.findall(text))!=collections.Counter(f'ZXQ{i:04d}QXZ' for i in range(len(parts))):return None
    for i,value in enumerate(parts):text=text.replace(f'ZXQ{i:04d}QXZ',value)
    if any(unicodedata.category(c)[0]=='C' for c in text):return None
    return text.strip()
def model_files(cache,lang):
    p=cache/(lang+'.argosmodel');pin=MODELS[lang]
    with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    if p.stat().st_size!=pin['bytes'] or sha!=pin['sha256']:raise ValueError('Translation model digest mismatch')
    target=cache/lang;target.mkdir(exist_ok=True)
    with zipfile.ZipFile(p) as archive:
        for n in archive.namelist():
            parts=Path(n).parts
            if len(parts)<2 or '..' in parts or n.endswith('/'):continue
            rel=Path(*parts[1:])
            if rel.name=='sentencepiece.model' or rel.parts[0]=='model':
                out=target/rel;out.parent.mkdir(parents=True,exist_ok=True)
                out.write_bytes(archive.read(n))
    return target
# Conservative factual refinement also runs on precomputed catalogs. Names,
# links, code and numeric-only tokens never acquire machine-generated suffixes.
DATE_SPAN=re.compile(r'(?i)\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}\s*[–-]\s*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}\b')
NUMBERS=re.compile(r'\d+(?:[.,:]\d+)*')
MAGNITUDE=re.compile(r'(?i)\b\d+(?:[.,]\d+)?\s+(?:thousand|million|billion|trillion|exabytes?|petabytes?|terabytes?|gigabytes?|signatures|bytes|seconds|minutes|hours)\b')
def refine(entries,lang):
    result={}
    for original,translated in entries.items():
        protected,parts=protect(original)
        # Standalone names, program names, contact details, dates and
        # punctuation/number-only labels are factual identifiers, not prose.
        if original in NAMES or (parts and not re.search(r'[A-Za-z0-9]',TOKEN.sub('',protected))):
            continue
        if collections.Counter(NUMBERS.findall(original))!=collections.Counter(NUMBERS.findall(translated)):
            continue
        if any(span not in translated for span in DATE_SPAN.findall(original)+MAGNITUDE.findall(original)):
            continue
        if any(part not in translated for part in parts):continue
        if translated and not any(unicodedata.category(c)[0]=='C' for c in translated):result[original]=translated
    # Known interface words and verified quantitative labels are curated.
    index=LANGS.index(lang)
    result.update({key:translations[index] for key,translations in LABELS.items()})
    return result

def generate(cache,lang):
    import ctranslate2,sentencepiece
    paths=model_files(cache,lang);index=LANGS.index(lang);texts=corpus()
    manual={key:vals[index] for key,vals in LABELS.items()}
    pairs=[(text,*protect(text)) for text in texts if text not in manual]
    out=dict(manual);fallback=0
    tok=sentencepiece.SentencePieceProcessor(model_file=str(paths/'sentencepiece.model'))
    model=ctranslate2.Translator(str(paths/'model'),device='cpu',intra_threads=3,compute_type='int8')
    # Translate at sentence boundaries: the upstream models work best on
    # short segments. Each original sentence gets its own bounded output.
    # Preserve exact placeholder inventories, and retain English instead of
    # silently dropping a named system, numeric claim or link.
    jobs=[]
    for index,(original,protected,parts) in enumerate(pairs):
        segments=re.split(r'(?<=[.!?;])\s+(?=[A-Z0-9ZX])',protected)
        for number,segment in enumerate(segments):
            jobs.append((index,number,segment))
    translated_parts=collections.defaultdict(list)
    for i in range(0,len(jobs),128):
        batch=jobs[i:i+128]
        results=model.translate_batch([tok.encode(segment,out_type=str) for _,_,segment in batch],beam_size=2,max_batch_size=2048,batch_type='tokens',max_decoding_length=512)
        for (index,number,segment),result in zip(batch,results):
            piece=tok.decode(result.hypotheses[0]).strip()
            tokens=collections.Counter(TOKEN.findall(segment))
            # Fail closed per sentence. A model may omit or alter a token.
            if not piece or collections.Counter(TOKEN.findall(piece))!=tokens or len(piece)<max(1,len(segment)*(0.15 if lang=='ja' else 0.35)):
                piece=segment
            translated_parts[index].append((number,piece))
        if i%512==0:print(lang,i,'of',len(jobs),flush=True)
    for index,(original,_,parts) in enumerate(pairs):
        translated=restore(' '.join(piece for _,piece in sorted(translated_parts[index])),parts)
        if not translated or len(translated)>max(80,4*len(original)) or translated==original:
            fallback+=1;continue
        out[original]=translated
    out=refine(out,lang)
    dest=ROOT/'site/assets/locales';dest.mkdir(exist_ok=True)
    catalog={'version':1,'language':lang,'method':'automatic machine translation','source_entries':len(texts),'entries':out}
    (dest/(lang+'.json')).write_text(json.dumps(catalog,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n')
    print(lang,'translated',len(out),'English retained',fallback,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--cache',type=Path,required=True);parser.add_argument('--language',choices=LANGS,required=True)
    args=parser.parse_args();generate(args.cache,args.language)
