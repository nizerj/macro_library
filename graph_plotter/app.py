#!/usr/bin/env python3
"""
MacroSeries Studio - Time Series Plotter & BCB Data Hub
Backend Server & CLI Tool for Macroeconomic and Financial Time Series Analysis.
"""

import sys
import os
import json
import time
import argparse
import webbrowser
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import urllib.request
import urllib.error

# Ensure cache directory exists
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# Common SGS metadata dictionary for quick identification
SGS_METADATA = {
    432: {"name": "Taxa Selic Meta (% a.a.)", "unit": "% a.a.", "freq": "Diária"},
    11: {"name": "Taxa CDI (% a.a.)", "unit": "% a.a.", "freq": "Diária"},
    433: {"name": "IPCA - Variação Mensal (%)", "unit": "%", "freq": "Mensal"},
    189: {"name": "IGP-M - Variação Mensal (%)", "unit": "%", "freq": "Mensal"},
    4537: {"name": "Dívida Bruta do Governo Geral - DBGG (% PIB)", "unit": "% do PIB", "freq": "Mensal"},
    4504: {"name": "Dívida Líquida do Setor Público - DLSP (% PIB)", "unit": "% do PIB", "freq": "Mensal"},
    25053: {"name": "Custo Médio da DPF em 12 meses (% a.a.)", "unit": "% a.a.", "freq": "Mensal"},
    1: {"name": "Taxa de Câmbio USD/BRL (PTAX Venda)", "unit": "R$", "freq": "Diária"},
    24363: {"name": "IBC-Br - Índice de Atividade Econômica", "unit": "Índice", "freq": "Mensal"},
    13522: {"name": "Meta para a Inflação (% a.a.)", "unit": "% a.a.", "freq": "Anual"},
    4380: {"name": "PIB Acumulado 12 Meses (R$ Milhões)", "unit": "R$ Milhões", "freq": "Mensal"},
    12: {"name": "Taxa Selic Acumulada no Mês (% a.m.)", "unit": "% a.m.", "freq": "Mensal"}
}

def parse_date_str(d_str: str) -> datetime:
    """Parse date from formats DD/MM/YYYY or YYYY-MM-DD."""
    d_str = d_str.strip()
    if "/" in d_str:
        parts = d_str.split("/")
        if len(parts) == 3:
            return datetime(int(parts[2]), int(parts[1]), int(parts[0]))
        elif len(parts) == 2:
            return datetime(int(parts[1]), int(parts[0]), 1)
    elif "-" in d_str:
        parts = d_str.split("-")
        if len(parts) == 3:
            return datetime(int(parts[0]), int(parts[1]), int(parts[2]))
        elif len(parts) == 2:
            return datetime(int(parts[0]), int(parts[1]), 1)
    elif len(d_str) == 4 and d_str.isdigit():
        return datetime(int(d_str), 1, 1)
    raise ValueError(f"Formato de data inválido: {d_str}")

def fetch_sgs_series(codigo: int, data_inicio: str = "01/01/2001", data_fim: str = None, use_cache: bool = True):
    """
    Fetch series data from BCB SGS API with safe pagination and local disk caching.
    Chunks requests into 5-year intervals to prevent 10-year limit and throttling errors.
    """
    start_dt = parse_date_str(data_inicio)
    end_dt = parse_date_str(data_fim) if data_fim else datetime.today()
    
    start_str_formatted = start_dt.strftime("%Y%m%d")
    end_str_formatted = end_dt.strftime("%Y%m%d")
    cache_file = os.path.join(CACHE_DIR, f"sgs_{codigo}_{start_str_formatted}_{end_str_formatted}.json")
    
    if use_cache and os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_data = json.load(f)
                if isinstance(cached_data, list) and len(cached_data) > 0:
                    return cached_data
        except Exception as e:
            print(f"[CACHE] Falha ao ler cache para série {codigo}: {e}")

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'application/json'
    }

    current_dt = start_dt
    all_records = []
    
    while current_dt <= end_dt:
        # 5-year chunking window
        next_dt = min(datetime(current_dt.year + 5, current_dt.month, current_dt.day), end_dt)
        
        str_chunk_inicio = current_dt.strftime("%d/%m/%Y")
        str_chunk_fim = next_dt.strftime("%d/%m/%Y")
        
        url = (
            f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?"
            f"formato=json&dataInicial={str_chunk_inicio}&dataFinal={str_chunk_fim}"
        )
        
        req = urllib.request.Request(url, headers=headers)
        success = False
        attempts = 0
        
        while not success and attempts < 3:
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    if resp.status == 200:
                        content = resp.read().decode('utf-8').strip()
                        if content:
                            chunk_json = json.loads(content)
                            if isinstance(chunk_json, list):
                                all_records.extend(chunk_json)
                        success = True
            except urllib.error.HTTPError as e:
                attempts += 1
                if e.code == 404:
                    success = True
                else:
                    time.sleep(1.0 * attempts)
            except Exception as e:
                attempts += 1
                time.sleep(1.0 * attempts)
                
        # Move forward by 1 day past chunk end
        if next_dt >= end_dt:
            break
        try:
            current_dt = datetime.fromordinal(next_dt.toordinal() + 1)
        except Exception:
            break
            
        time.sleep(0.35)  # Safe pause to protect IP against rate-limits

    # Deduplicate records by date
    unique_dict = {}
    for item in all_records:
        d = item.get("data")
        if d:
            unique_dict[d] = item.get("valor")
            
    sorted_records = [{"data": k, "valor": v} for k, v in unique_dict.items()]
    
    # Save to local cache
    if sorted_records:
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(sorted_records, f, ensure_ascii=False)
        except Exception as e:
            print(f"[CACHE] Erro ao gravar cache: {e}")

    return sorted_records

def proxy_url(target_url: str) -> str:
    """Fetch external URL (e.g., CSV file or raw data) and return content."""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    req = urllib.request.Request(target_url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode('utf-8', errors='replace')


class MacroSeriesRequestHandler(SimpleHTTPRequestHandler):
    """HTTP Request Handler providing REST endpoints and serving static UI files."""

    def __init__(self, *args, **kwargs):
        directory = os.path.dirname(os.path.abspath(__file__))
        super().__init__(*args, directory=directory, **kwargs)

    def end_headers(self):
        # Enable CORS for local integration
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/api/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            cached_files = [f for f in os.listdir(CACHE_DIR) if f.startswith("sgs_") and f.endswith(".json")]
            resp_data = {
                "status": "online",
                "version": "2.0.0",
                "app": "MacroSeries Studio",
                "cached_series_count": len(cached_files),
                "presets": SGS_METADATA
            }
            self.wfile.write(json.dumps(resp_data, ensure_ascii=False).encode("utf-8"))
            return

        elif path == "/api/sgs":
            code_str = query.get("code", [""])[0].strip()
            if not code_str or not code_str.isdigit():
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Código SGS inválido ou ausente."}).encode("utf-8"))
                return

            code = int(code_str)
            start_date = query.get("start", ["01/01/2001"])[0].strip()
            end_date = query.get("end", [None])[0]
            if end_date:
                end_date = end_date.strip()

            meta = SGS_METADATA.get(code, {"name": f"Série SGS {code}", "unit": "Valor", "freq": "N/A"})

            try:
                records = fetch_sgs_series(code, start_date, end_date)
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                response = {
                    "code": code,
                    "metadata": meta,
                    "count": len(records),
                    "data": records
                }
                self.wfile.write(json.dumps(response, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
            return

        elif path == "/api/fetch_url":
            target_url = query.get("url", [""])[0].strip()
            if not target_url or not (target_url.startswith("http://") or target_url.startswith("https://")):
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "URL inválida ou ausente."}).encode("utf-8"))
                return

            try:
                content = proxy_url(target_url)
                self.send_response(200)
                # If CSV or plain text
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(content.encode("utf-8"))
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"Erro ao acessar URL: {str(e)}"}).encode("utf-8"))
            return

        # Default static file handling
        return super().do_GET()


def run_cli_plot(series_list, start_date="01/01/2001", output_png=None):
    """Run publication-ready dual-axis Matplotlib plot using fetched SGS data."""
    try:
        import pandas as pd
        import matplotlib.pyplot as plt
    except ImportError:
        print("[ERRO] Para modo de plotagem CLI, pandas e matplotlib são necessários.")
        print("Instale com: pip install pandas matplotlib")
        sys.exit(1)

    print(f"\n[CLI] Buscando dados do Banco Central (SGS) a partir de {start_date}...")
    dfs = {}
    
    for code in series_list:
        meta = SGS_METADATA.get(code, {"name": f"Série {code}"})
        print(f" -> Baixando série {code} ({meta['name']})...")
        records = fetch_sgs_series(code, data_inicio=start_date)
        if not records:
            print(f"    [AVISO] Nenhum registro retornado para a série {code}.")
            continue
        df = pd.DataFrame(records)
        df['data'] = pd.to_datetime(df['data'], format='%d/%m/%Y')
        df['valor'] = pd.to_numeric(df['valor'], errors='coerce')
        df.set_index('data', inplace=True)
        df = df[~df.index.duplicated(keep='first')]
        dfs[code] = df['valor']

    if not dfs:
        print("[ERRO] Nenhuma série pôde ser carregada.")
        return

    df_combined = pd.DataFrame(dfs).ffill().dropna(how='all')
    
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    
    # If 432, 25053, and 4537 are present, generate the exact 2-panel chart
    if set([432, 25053, 4537]).issubset(set(series_list)):
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
        
        # Panel 1: Selic vs Custo Médio
        ax1.plot(df_combined.index, df_combined[432], label='Taxa Selic Meta', color='#dc2626', linewidth=2)
        ax1.plot(df_combined.index, df_combined[25053], label='Custo Médio DPF 12M', color='#1e3a8a', linewidth=2)
        ax1.set_title('Taxa Selic vs. Custo Médio da Dívida Pública Federal', fontsize=13, fontweight='bold', pad=10)
        ax1.set_ylabel('Taxa (% a.a.)', fontsize=11)
        ax1.legend(loc='upper right', frameon=True)
        ax1.grid(True, linestyle='--', alpha=0.6)

        # Panel 2: Selic vs DBGG (Twin Y Axes)
        color_selic = '#dc2626'
        color_dbgg = '#475569'

        ax2.set_xlabel('Ano', fontsize=11)
        ax2.set_ylabel('Taxa Selic (% a.a.)', color=color_selic, fontsize=11)
        l1 = ax2.plot(df_combined.index, df_combined[432], color=color_selic, label='Taxa Selic Meta', linewidth=2)
        ax2.tick_params(axis='y', labelcolor=color_selic)

        ax_twin = ax2.twinx()
        ax_twin.set_ylabel('DBGG (% do PIB)', color=color_dbgg, fontsize=11)
        l2 = ax_twin.plot(df_combined.index, df_combined[4537], color=color_dbgg, label='DBGG (% PIB)', linewidth=2, linestyle='--')
        ax_twin.tick_params(axis='y', labelcolor=color_dbgg)
        ax_twin.grid(False)

        lines = l1 + l2
        labels = [l.get_label() for l in lines]
        ax2.legend(lines, labels, loc='upper left', frameon=True)
        ax2.set_title('Evolução da Dívida Bruta (DBGG) e Ciclos de Juros', fontsize=13, fontweight='bold', pad=10)

        plt.tight_layout()
    else:
        # Generic multi-series plot
        fig, ax = plt.subplots(figsize=(12, 6))
        for code in series_list:
            if code in df_combined.columns:
                name = SGS_METADATA.get(code, {}).get("name", f"Série {code}")
                ax.plot(df_combined.index, df_combined[code], label=name, linewidth=2)
        ax.set_title('Séries Temporais Selecionadas (Banco Central)', fontsize=13, fontweight='bold')
        ax.set_ylabel('Valor', fontsize=11)
        ax.set_xlabel('Data', fontsize=11)
        ax.legend(loc='best', frameon=True)
        ax.grid(True, linestyle='--', alpha=0.6)
        plt.tight_layout()

    if output_png:
        plt.savefig(output_png, dpi=300)
        print(f"[OK] Gráfico salvo com sucesso em: {output_png}")
    else:
        print("[OK] Exibindo gráfico...")
        plt.show()


def main():
    parser = argparse.ArgumentParser(description="MacroSeries Studio - Time Series Plotter & BCB Data Hub")
    parser.add_argument("--port", type=int, default=8000, help="Porta do servidor web local (padrão: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Não abre automaticamente o navegador ao iniciar")
    parser.add_argument("--cli", action="store_true", help="Executa modo de plotagem direto via linha de comando")
    parser.add_argument("--series", type=str, default="432,25053,4537", help="Códigos SGS separados por vírgula para modo CLI")
    parser.add_argument("--start", type=str, default="01/01/2001", help="Data de início (DD/MM/AAAA) para modo CLI")
    parser.add_argument("--output", type=str, default=None, help="Caminho do arquivo PNG de saída para salvar o gráfico")

    args = parser.parse_args()

    if args.cli:
        series_codes = [int(s.strip()) for s in args.series.split(",") if s.strip().isdigit()]
        run_cli_plot(series_codes, start_date=args.start, output_png=args.output)
        return

    # Start local web server
    port = args.port
    server = None
    for p in range(port, port + 10):
        try:
            server = HTTPServer(("127.0.0.1", p), MacroSeriesRequestHandler)
            port = p
            break
        except OSError:
            continue

    if not server:
        print(f"[ERRO] Não foi possível vincular o servidor nas portas {args.port} a {args.port + 10}.")
        sys.exit(1)

    url = f"http://127.0.0.1:{port}"
    print("=" * 65)
    print("  MacroSeries Studio - Time Series Plotter & BCB Hub")
    print("=" * 65)
    print(f"  Servidor local rodando em: {url}")
    print(f"  API de Séries BCB (SGS):    {url}/api/sgs?code=432")
    print(f"  Diretório de cache:         {CACHE_DIR}")
    print("  Pressione Ctrl+C para encerrar o servidor.")
    print("=" * 65)

    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Servidor encerrado com sucesso.")
        server.server_close()


if __name__ == "__main__":
    main()
