"""
Indicator Catalog for Brazilian National and International Macroeconomic Time-Series.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional, List


class Frequency(str, Enum):
    DAILY = "Daily"
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"


class Domain(str, Enum):
    NATIONAL = "National"
    INTERNATIONAL = "International"


class Category(str, Enum):
    # National categories
    MONETARY_POLICY = "Monetary Policy"
    INFLATION_PRICES = "Inflation & Prices"
    ECONOMIC_ACTIVITY = "Economic Activity"
    LABOR_MARKET = "Labor Market"
    FISCAL_DEBT = "Fiscal & Public Debt"
    CREDIT_BANKING = "Credit & Banking"
    EXTERNAL_SECTOR = "External Sector"

    # International categories
    GLOBAL_RATES = "Global Rates & Bonds"
    GLOBAL_INFLATION = "Global Inflation"
    GLOBAL_ACTIVITY = "Global Activity & Labor"
    COMMODITIES = "Commodities"
    GLOBAL_RISK_FX = "Global Risk & FX"


class ProviderType(str, Enum):
    BCB = "bcb"
    IPEA = "ipea"
    B3 = "b3"
    FRED = "fred"
    YAHOO = "yahoo"


@dataclass(frozen=True)
class IndicatorMeta:
    id: str
    name: str
    domain: Domain
    category: Category
    frequency: Frequency
    source_entity: str
    primary_metric: str
    code: str
    provider: ProviderType
    description: str


# Comprehensive registry: 70+ National (Brazilian) + 50+ International (Global) = 120+ Series
INDICATORS: Dict[str, IndicatorMeta] = {
    # =========================================================================
    # NATIONAL (BRAZIL) - MONETARY POLICY & INTEREST RATES
    # =========================================================================
    "SELIC_OVER": IndicatorMeta(
        id="SELIC_OVER",
        name="Selic Over",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.DAILY,
        source_entity="BCB",
        primary_metric="% a.a. (252 b.d.)",
        code="1178",
        provider=ProviderType.BCB,
        description="Taxa média Selic diária apurada no Selic anualizada base 252.",
    ),
    "SELIC_META": IndicatorMeta(
        id="SELIC_META",
        name="Meta Selic Copom",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.DAILY,
        source_entity="BCB",
        primary_metric="% a.a.",
        code="432",
        provider=ProviderType.BCB,
        description="Meta para a taxa Selic fixada pelo Comitê de Política Monetária (Copom).",
    ),
    "CDI": IndicatorMeta(
        id="CDI",
        name="CDI Anualizado",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.DAILY,
        source_entity="B3 / BCB",
        primary_metric="% a.a. (252 b.d.)",
        code="4389",
        provider=ProviderType.BCB,
        description="Taxa média dos Certificados de Depósito Interfinanceiro (anualizada base 252).",
    ),
    "CDI_DAILY": IndicatorMeta(
        id="CDI_DAILY",
        name="CDI Diário",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.DAILY,
        source_entity="B3 / BCB",
        primary_metric="% daily",
        code="12",
        provider=ProviderType.BCB,
        description="Taxa diária de juros do CDI (% ao dia).",
    ),
    "TR": IndicatorMeta(
        id="TR",
        name="Taxa Referencial (TR)",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% monthly",
        code="226",
        provider=ProviderType.BCB,
        description="Taxa Referencial (TR) divulgada pelo Banco Central.",
    ),
    "TLP": IndicatorMeta(
        id="TLP",
        name="Taxa de Longo Prazo (TLP)",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% a.a.",
        code="27574",
        provider=ProviderType.BCB,
        description="Taxa de Longo Prazo apurada para financiamentos do BNDES.",
    ),
    "TJLP": IndicatorMeta(
        id="TJLP",
        name="TJLP Histórica",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% a.a.",
        code="256",
        provider=ProviderType.BCB,
        description="Taxa de Juros de Longo Prazo histórica do BNDES.",
    ),
    "POUPANCA": IndicatorMeta(
        id="POUPANCA",
        name="Rendimento da Poupança",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% monthly",
        code="196",
        provider=ProviderType.BCB,
        description="Rendimento nominal dos depósitos de caderneta de poupança.",
    ),
    "M0_BASE": IndicatorMeta(
        id="M0_BASE",
        name="Base Monetária (M0)",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="1788",
        provider=ProviderType.BCB,
        description="Base monetária restrita - Saldo em final de período.",
    ),
    "M1": IndicatorMeta(
        id="M1",
        name="Meios de Pagamento M1",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="27788",
        provider=ProviderType.BCB,
        description="Meios de pagamento M1 (papel-moeda em poder do público + depósitos à vista).",
    ),
    "M2": IndicatorMeta(
        id="M2",
        name="Meios de Pagamento M2",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="27810",
        provider=ProviderType.BCB,
        description="Meios de pagamento M2 (M1 + depósitos de poupança + títulos emitidos por IFs).",
    ),
    "M3": IndicatorMeta(
        id="M3",
        name="Meios de Pagamento M3",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="27812",
        provider=ProviderType.BCB,
        description="Meios de pagamento M3 (M2 + cotas de fundos de renda fixa + compromissadas com títulos públicos).",
    ),
    "M4": IndicatorMeta(
        id="M4",
        name="Meios de Pagamento M4",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="27814",
        provider=ProviderType.BCB,
        description="Meios de pagamento M4 ampliado (M3 + títulos públicos de alta liquidez).",
    ),
    "OPER_COMPROMISSADAS": IndicatorMeta(
        id="OPER_COMPROMISSADAS",
        name="Operações Compromissadas BCB",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% PIB",
        code="13762",
        provider=ProviderType.BCB,
        description="Operações compromissadas realizadas pelo BCB em proporção do PIB.",
    ),
    "DI_FUTURES": IndicatorMeta(
        id="DI_FUTURES",
        name="DI Futures Curve",
        domain=Domain.NATIONAL,
        category=Category.MONETARY_POLICY,
        frequency=Frequency.DAILY,
        source_entity="B3",
        primary_metric="% a.a. per vertex",
        code="B3_DI1",
        provider=ProviderType.B3,
        description="Curva a termo de juros futuros de DI1 da B3 com vértices padronizados.",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - INFLATION & PRICES
    # =========================================================================
    "IPCA": IndicatorMeta(
        id="IPCA",
        name="IPCA Mensal",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="% monthly",
        code="433",
        provider=ProviderType.BCB,
        description="Índice Nacional de Preços ao Consumidor Amplo (variação mensal %).",
    ),
    "IPCA_12M": IndicatorMeta(
        id="IPCA_12M",
        name="IPCA Acumulado 12M",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE / BCB",
        primary_metric="% 12M",
        code="13522",
        provider=ProviderType.BCB,
        description="IPCA acumulado nos últimos 12 meses.",
    ),
    "IPCA_15": IndicatorMeta(
        id="IPCA_15",
        name="IPCA-15 Mensal",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="% monthly",
        code="7478",
        provider=ProviderType.BCB,
        description="Índice Nacional de Preços ao Consumidor Amplo-15 (prévia mensal %).",
    ),
    "IPCA_15_12M": IndicatorMeta(
        id="IPCA_15_12M",
        name="IPCA-15 Acumulado 12M",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE / BCB",
        primary_metric="% 12M",
        code="13521",
        provider=ProviderType.BCB,
        description="IPCA-15 acumulado nos últimos 12 meses.",
    ),
    "IPCA_NUCLEO_MS": IndicatorMeta(
        id="IPCA_NUCLEO_MS",
        name="IPCA Núcleo Médias Aparadas",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% monthly",
        code="4466",
        provider=ProviderType.BCB,
        description="Núcleo IPCA calculado pelo método de médias aparadas com suavização.",
    ),
    "IPCA_NUCLEO_DP": IndicatorMeta(
        id="IPCA_NUCLEO_DP",
        name="IPCA Núcleo Dupla Ponderação",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% monthly",
        code="11426",
        provider=ProviderType.BCB,
        description="Núcleo IPCA calculado pelo método de dupla ponderação.",
    ),
    "IPCA_NUCLEO_EX3": IndicatorMeta(
        id="IPCA_NUCLEO_EX3",
        name="IPCA Núcleo Exclusão EX3",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% monthly",
        code="27839",
        provider=ProviderType.BCB,
        description="Núcleo IPCA por exclusão de itens voláteis (alimentos e combustíveis).",
    ),
    "IPCA_DIFUSAO": IndicatorMeta(
        id="IPCA_DIFUSAO",
        name="Índice de Difusão IPCA",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% of items",
        code="21379",
        provider=ProviderType.BCB,
        description="Proporção de subitens do IPCA com variação positiva no mês.",
    ),
    "IPCA_LIVRES": IndicatorMeta(
        id="IPCA_LIVRES",
        name="IPCA Preços Livres",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE / BCB",
        primary_metric="% monthly",
        code="11428",
        provider=ProviderType.BCB,
        description="Variação mensal dos preços livres da economia.",
    ),
    "IPCA_ADMINISTRADOS": IndicatorMeta(
        id="IPCA_ADMINISTRADOS",
        name="IPCA Preços Monitorados",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE / BCB",
        primary_metric="% monthly",
        code="4449",
        provider=ProviderType.BCB,
        description="Variação mensal dos preços administrados/regulados por órgãos públicos.",
    ),
    "IPCA_SERVICOS": IndicatorMeta(
        id="IPCA_SERVICOS",
        name="IPCA Serviços",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE / BCB",
        primary_metric="% monthly",
        code="10844",
        provider=ProviderType.BCB,
        description="Variação mensal do grupo serviços no IPCA.",
    ),
    "IGP_M": IndicatorMeta(
        id="IGP_M",
        name="IGP-M Mensal",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="% monthly",
        code="189",
        provider=ProviderType.BCB,
        description="Índice Geral de Preços do Mercado (variação mensal %).",
    ),
    "IGP_DI": IndicatorMeta(
        id="IGP_DI",
        name="IGP-DI Mensal",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="% monthly",
        code="190",
        provider=ProviderType.BCB,
        description="Índice Geral de Preços - Disponibilidade Interna.",
    ),
    "IPA_M": IndicatorMeta(
        id="IPA_M",
        name="IPA-M Preços Produtor",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="% monthly",
        code="7450",
        provider=ProviderType.BCB,
        description="Índice de Preços ao Produtor Amplo - Mercado (IPA-M).",
    ),
    "INCC_M": IndicatorMeta(
        id="INCC_M",
        name="INCC-M Custo Construção",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="% monthly",
        code="192",
        provider=ProviderType.BCB,
        description="Índice Nacional de Custo da Construção - Mercado.",
    ),
    "IPC_FIPE": IndicatorMeta(
        id="IPC_FIPE",
        name="IPC-Fipe São Paulo",
        domain=Domain.NATIONAL,
        category=Category.INFLATION_PRICES,
        frequency=Frequency.MONTHLY,
        source_entity="Fipe",
        primary_metric="% monthly",
        code="74",
        provider=ProviderType.BCB,
        description="Índice de Preços ao Consumidor de São Paulo (Fipe).",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - ECONOMIC ACTIVITY & GDP
    # =========================================================================
    "IBC_BR": IndicatorMeta(
        id="IBC_BR",
        name="IBC-Br Dessazonalizado",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="Index number",
        code="24364",
        provider=ProviderType.BCB,
        description="Índice de Atividade Econômica do Banco Central com ajuste sazonal.",
    ),
    "IBC_BR_RAW": IndicatorMeta(
        id="IBC_BR_RAW",
        name="IBC-Br sem Ajuste",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="Index number",
        code="24363",
        provider=ProviderType.BCB,
        description="Índice de Atividade Econômica do Banco Central sem ajuste sazonal.",
    ),
    "PIB_MENSAL_VALOR": IndicatorMeta(
        id="PIB_MENSAL_VALOR",
        name="PIB Mensal Corrente",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="4380",
        provider=ProviderType.BCB,
        description="PIB mensal estimado a valores correntes pelo Banco Central.",
    ),
    "PIB_12M_USD": IndicatorMeta(
        id="PIB_12M_USD",
        name="PIB 12M em Dólares",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="USD (Billions)",
        code="4385",
        provider=ProviderType.BCB,
        description="PIB acumulado em 12 meses em dólares americanos.",
    ),
    "PROD_INDUSTRIAL_GERAL": IndicatorMeta(
        id="PROD_INDUSTRIAL_GERAL",
        name="Produção Industrial PIM-PF",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="Index number",
        code="21859",
        provider=ProviderType.BCB,
        description="Pesquisa Industrial Mensal (PIM-PF) Produção Física com ajuste.",
    ),
    "PROD_IND_BENS_CAPITAL": IndicatorMeta(
        id="PROD_IND_BENS_CAPITAL",
        name="Produção Bens de Capital",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="Index number",
        code="21861",
        provider=ProviderType.BCB,
        description="Produção física de bens de capital (proxy de investimento/FBCF).",
    ),
    "VAREJO_RESTRITO": IndicatorMeta(
        id="VAREJO_RESTRITO",
        name="Vendas no Varejo Restrito",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="Index number",
        code="1455",
        provider=ProviderType.BCB,
        description="Pesquisa Mensal de Comércio (PMC) - Volume de vendas no varejo restrito.",
    ),
    "VAREJO_AMPLIADO": IndicatorMeta(
        id="VAREJO_AMPLIADO",
        name="Vendas no Varejo Ampliado",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="Index number",
        code="20348",
        provider=ProviderType.BCB,
        description="PMC - Volume de vendas no varejo ampliado (inclui veículos e materiais de construção).",
    ),
    "CONF_INDUSTRIA_ICI": IndicatorMeta(
        id="CONF_INDUSTRIA_ICI",
        name="Confiança da Indústria (ICI)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="Points (100 = neutral)",
        code="3685",
        provider=ProviderType.BCB,
        description="Índice de Confiança da Indústria apurado pela FGV IBRE.",
    ),
    "CONF_CONSUMIDOR_ICC": IndicatorMeta(
        id="CONF_CONSUMIDOR_ICC",
        name="Confiança do Consumidor (ICC)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="Points (100 = neutral)",
        code="3684",
        provider=ProviderType.BCB,
        description="Índice de Confiança do Consumidor apurado pela FGV IBRE.",
    ),
    "CONF_SERVICOS_ICS": IndicatorMeta(
        id="CONF_SERVICOS_ICS",
        name="Confiança de Serviços (ICS)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="Points (100 = neutral)",
        code="19985",
        provider=ProviderType.BCB,
        description="Índice de Confiança de Serviços apurado pela FGV IBRE.",
    ),
    "CONF_COMERCIO_ICOM": IndicatorMeta(
        id="CONF_COMERCIO_ICOM",
        name="Confiança do Comércio (ICOM)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="Points (100 = neutral)",
        code="19986",
        provider=ProviderType.BCB,
        description="Índice de Confiança do Comércio apurado pela FGV IBRE.",
    ),
    "NUCI_FGV": IndicatorMeta(
        id="NUCI_FGV",
        name="Capacidade Instalada (NUCI)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="FGV",
        primary_metric="%",
        code="1344",
        provider=ProviderType.BCB,
        description="Nível de Utilização da Capacidade Instalada da Indústria (FGV).",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - LABOR MARKET & INCOME
    # =========================================================================
    "DESEMPREGO_PNADC": IndicatorMeta(
        id="DESEMPREGO_PNADC",
        name="Taxa de Desocupação PNADC",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="%",
        code="24369",
        provider=ProviderType.BCB,
        description="Taxa de desocupação oficial apurada pela PNAD Contínua.",
    ),
    "POP_OCUPADA_PNADC": IndicatorMeta(
        id="POP_OCUPADA_PNADC",
        name="População Ocupada",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="Thousand people",
        code="24370",
        provider=ProviderType.BCB,
        description="População ocupada total no mercado de trabalho brasileiro.",
    ),
    "RENDIMENTO_REAL_HABITUAL": IndicatorMeta(
        id="RENDIMENTO_REAL_HABITUAL",
        name="Rendimento Real Habitual",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="R$",
        code="24379",
        provider=ProviderType.BCB,
        description="Rendimento médio real habitual de todos os trabalhos.",
    ),
    "MASSA_SALARIAL_REAL": IndicatorMeta(
        id="MASSA_SALARIAL_REAL",
        name="Massa Salarial Real",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="IBGE",
        primary_metric="R$ (Millions)",
        code="24382",
        provider=ProviderType.BCB,
        description="Massa de rendimento real habitual de todos os trabalhos.",
    ),
    "SALDO_CAGED": IndicatorMeta(
        id="SALDO_CAGED",
        name="Saldo Líquido Emprego Novo Caged",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="MTE",
        primary_metric="Jobs created",
        code="28532",
        provider=ProviderType.BCB,
        description="Saldo líquido de postos formais de trabalho com carteira assinada (Novo Caged).",
    ),
    "SALARIO_MINIMO": IndicatorMeta(
        id="SALARIO_MINIMO",
        name="Salário Mínimo Nominal",
        domain=Domain.NATIONAL,
        category=Category.LABOR_MARKET,
        frequency=Frequency.MONTHLY,
        source_entity="Governo Federal",
        primary_metric="R$",
        code="1619",
        provider=ProviderType.BCB,
        description="Valor do Salário Mínimo nominal nacional.",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - FISCAL SECTOR & PUBLIC DEBT
    # =========================================================================
    "RESULTADO_PRIMARIO_CONSOL": IndicatorMeta(
        id="RESULTADO_PRIMARIO_CONSOL",
        name="Resultado Primário Consolidado",
        domain=Domain.NATIONAL,
        category=Category.FISCAL_DEBT,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="4649",
        provider=ProviderType.BCB,
        description="Resultado primário do setor público consolidado no mês.",
    ),
    "RESULTADO_NOMINAL_CONSOL": IndicatorMeta(
        id="RESULTADO_NOMINAL_CONSOL",
        name="Resultado Nominal Consolidado",
        domain=Domain.NATIONAL,
        category=Category.FISCAL_DEBT,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="4648",
        provider=ProviderType.BCB,
        description="Resultado nominal (necessidade de financiamento) do setor público consolidado.",
    ),
    "RESULTADO_PRIMARIO_GOV_CENTRAL": IndicatorMeta(
        id="RESULTADO_PRIMARIO_GOV_CENTRAL",
        name="Resultado Primário Governo Central",
        domain=Domain.NATIONAL,
        category=Category.FISCAL_DEBT,
        frequency=Frequency.MONTHLY,
        source_entity="STN",
        primary_metric="R$ (Millions)",
        code="4650",
        provider=ProviderType.BCB,
        description="Resultado primário do Governo Central (Tesouro Nacional + Previdência + BCB).",
    ),
    "DBGG_PIB": IndicatorMeta(
        id="DBGG_PIB",
        name="Dívida Bruta do Governo Geral (DBGG)",
        domain=Domain.NATIONAL,
        category=Category.FISCAL_DEBT,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% PIB",
        code="4537",
        provider=ProviderType.BCB,
        description="Dívida Bruta do Governo Geral em relação ao PIB nacional.",
    ),
    "DLSP_PIB": IndicatorMeta(
        id="DLSP_PIB",
        name="Dívida Líquida do Setor Público (DLSP)",
        domain=Domain.NATIONAL,
        category=Category.FISCAL_DEBT,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% PIB",
        code="4503",
        provider=ProviderType.BCB,
        description="Dívida Líquida do Setor Público consolidado em relação ao PIB.",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - CREDIT & BANKING MARKET
    # =========================================================================
    "CREDITO_TOTAL_SALDO": IndicatorMeta(
        id="CREDITO_TOTAL_SALDO",
        name="Saldo Total de Crédito SFN",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="20539",
        provider=ProviderType.BCB,
        description="Saldo total das operações de crédito do Sistema Financeiro Nacional.",
    ),
    "CREDITO_PF_SALDO": IndicatorMeta(
        id="CREDITO_PF_SALDO",
        name="Saldo Crédito Pessoa Física",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="20540",
        provider=ProviderType.BCB,
        description="Saldo das operações de crédito destinadas a pessoas físicas.",
    ),
    "CREDITO_PJ_SALDO": IndicatorMeta(
        id="CREDITO_PJ_SALDO",
        name="Saldo Crédito Pessoa Jurídica",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="20541",
        provider=ProviderType.BCB,
        description="Saldo das operações de crédito destinadas a pessoas jurídicas (empresas).",
    ),
    "CONCESSOES_CREDITO": IndicatorMeta(
        id="CONCESSOES_CREDITO",
        name="Concessões Totais de Crédito",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="R$ (Millions)",
        code="20631",
        provider=ProviderType.BCB,
        description="Volume mensal de novos empréstimos e financiamentos concedidos.",
    ),
    "TAXA_JUROS_CREDITO_TOTAL": IndicatorMeta(
        id="TAXA_JUROS_CREDITO_TOTAL",
        name="Taxa Média de Juros Crédito",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="% a.a.",
        code="20713",
        provider=ProviderType.BCB,
        description="Taxa média de juros cobrada nas operações de crédito do SFN.",
    ),
    "SPREAD_BANCARIO_TOTAL": IndicatorMeta(
        id="SPREAD_BANCARIO_TOTAL",
        name="Spread Bancário Total",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="Percentage points",
        code="20783",
        provider=ProviderType.BCB,
        description="Spread médio do sistema financeiro (taxa de crédito menos custo de captação).",
    ),
    "INADIMPLENCIA_TOTAL": IndicatorMeta(
        id="INADIMPLENCIA_TOTAL",
        name="Inadimplência Carteira Crédito (>90d)",
        domain=Domain.NATIONAL,
        category=Category.CREDIT_BANKING,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="%",
        code="21082",
        provider=ProviderType.BCB,
        description="Taxa de inadimplência da carteira de crédito total do SFN com atrasos acima de 90 dias.",
    ),

    # =========================================================================
    # NATIONAL (BRAZIL) - EXTERNAL SECTOR & BALANCE OF PAYMENTS
    # =========================================================================
    "BALANCA_COMERCIAL_SALDO": IndicatorMeta(
        id="BALANCA_COMERCIAL_SALDO",
        name="Balança Comercial Saldo",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="Secex / BCB",
        primary_metric="USD (Millions)",
        code="22701",
        provider=ProviderType.BCB,
        description="Saldo da balança comercial de mercadorias no mês (FOB).",
    ),
    "EXPORTACOES_TOTAIS": IndicatorMeta(
        id="EXPORTACOES_TOTAIS",
        name="Exportações Mensais",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="Secex / BCB",
        primary_metric="USD (Millions)",
        code="22702",
        provider=ProviderType.BCB,
        description="Valor total das exportações brasileiras no mês.",
    ),
    "IMPORTACOES_TOTAIS": IndicatorMeta(
        id="IMPORTACOES_TOTAIS",
        name="Importações Mensais",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="Secex / BCB",
        primary_metric="USD (Millions)",
        code="22703",
        provider=ProviderType.BCB,
        description="Valor total das importações brasileiras no mês.",
    ),
    "CURRENT_ACCOUNT": IndicatorMeta(
        id="CURRENT_ACCOUNT",
        name="Transações Correntes",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="USD (Millions)",
        code="22708",
        provider=ProviderType.BCB,
        description="Balanço de pagamentos - Transações correntes - Saldo mensal (US$ milhões).",
    ),
    "INVESTIMENTO_DIRETO_IDP": IndicatorMeta(
        id="INVESTIMENTO_DIRETO_IDP",
        name="Investimento Direto no País (IDP)",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="USD (Millions)",
        code="22885",
        provider=ProviderType.BCB,
        description="Ingresso líquido de Investimento Direto no País (IDP).",
    ),
    "RESERVAS_INTERNACIONAIS": IndicatorMeta(
        id="RESERVAS_INTERNACIONAIS",
        name="Reservas Internacionais Totais",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.DAILY,
        source_entity="BCB",
        primary_metric="USD (Millions)",
        code="3546",
        provider=ProviderType.BCB,
        description="Estoque total das reservas internacionais do Brasil.",
    ),
    "CAMBIO_REER": IndicatorMeta(
        id="CAMBIO_REER",
        name="Câmbio Efetivo Real (REER)",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.MONTHLY,
        source_entity="BCB",
        primary_metric="Index number",
        code="11752",
        provider=ProviderType.BCB,
        description="Taxa de câmbio efetiva real ponderada por parceiros comerciais deflacionada pelo IPCA.",
    ),
    "USD_BRL": IndicatorMeta(
        id="USD_BRL",
        name="USD/BRL (PTAX Venda)",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.DAILY,
        source_entity="BCB",
        primary_metric="BRL per USD",
        code="1",
        provider=ProviderType.BCB,
        description="Taxa de câmbio comercial do Dólar americano (PTAX venda).",
    ),
    "EUR_BRL": IndicatorMeta(
        id="EUR_BRL",
        name="EUR/BRL (PTAX Venda)",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.DAILY,
        source_entity="BCB",
        primary_metric="BRL per EUR",
        code="21619",
        provider=ProviderType.BCB,
        description="Taxa de câmbio oficial do Euro em relação ao Real.",
    ),
    "EMBI_BRASIL": IndicatorMeta(
        id="EMBI_BRASIL",
        name="EMBI+ Brasil",
        domain=Domain.NATIONAL,
        category=Category.EXTERNAL_SECTOR,
        frequency=Frequency.DAILY,
        source_entity="J.P. Morgan / IPEA",
        primary_metric="Basis points (bps)",
        code="JPM366_EMBI366",
        provider=ProviderType.IPEA,
        description="Indicador Risco-Brasil - EMBI+ Brasil (spread soberano em pontos base).",
    ),

    # =========================================================================
    # INTERNATIONAL - GLOBAL RATES & SOVEREIGN YIELD CURVES
    # =========================================================================
    "US_FEDFUNDS": IndicatorMeta(
        id="US_FEDFUNDS",
        name="US Federal Funds Rate",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.MONTHLY,
        source_entity="Federal Reserve",
        primary_metric="% a.a.",
        code="FEDFUNDS",
        provider=ProviderType.FRED,
        description="Federal Funds Effective Rate (taxa básica de juros do Fed).",
    ),
    "US_FEDFUNDS_DAILY": IndicatorMeta(
        id="US_FEDFUNDS_DAILY",
        name="US Fed Funds Daily (DFF)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="Federal Reserve",
        primary_metric="% a.a.",
        code="DFF",
        provider=ProviderType.FRED,
        description="Daily Effective Federal Funds Rate.",
    ),
    "US_SOFR": IndicatorMeta(
        id="US_SOFR",
        name="US SOFR Rate",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="NY Fed",
        primary_metric="% a.a.",
        code="SOFR",
        provider=ProviderType.FRED,
        description="Secured Overnight Financing Rate (benchmark de empréstimos em dólar pós-Libor).",
    ),
    "ECB_DEPOSIT_RATE": IndicatorMeta(
        id="ECB_DEPOSIT_RATE",
        name="ECB Deposit Facility Rate",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="ECB",
        primary_metric="% a.a.",
        code="ECBDFR",
        provider=ProviderType.FRED,
        description="Taxa básica de juros de depósito do Banco Central Europeu.",
    ),
    "US_TREASURY_2Y": IndicatorMeta(
        id="US_TREASURY_2Y",
        name="US Treasury 2-Year Yield",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="% a.a.",
        code="DGS2",
        provider=ProviderType.FRED,
        description="Rendimento dos títulos de 2 anos do Tesouro Americano.",
    ),
    "US_TREASURY_5Y": IndicatorMeta(
        id="US_TREASURY_5Y",
        name="US Treasury 5-Year Yield",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="% a.a.",
        code="DGS5",
        provider=ProviderType.FRED,
        description="Rendimento dos títulos de 5 anos do Tesouro Americano.",
    ),
    "US_TREASURY_10Y": IndicatorMeta(
        id="US_TREASURY_10Y",
        name="US Treasury 10-Year Yield",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="% a.a.",
        code="DGS10",
        provider=ProviderType.FRED,
        description="Rendimento dos títulos de 10 anos do Tesouro Americano (benchmark global de risco livre).",
    ),
    "US_TREASURY_30Y": IndicatorMeta(
        id="US_TREASURY_30Y",
        name="US Treasury 30-Year Yield",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="% a.a.",
        code="DGS30",
        provider=ProviderType.FRED,
        description="Rendimento dos títulos de 30 anos do Tesouro Americano.",
    ),
    "US_CURVE_10Y_2Y": IndicatorMeta(
        id="US_CURVE_10Y_2Y",
        name="US Yield Curve Slope (10Y - 2Y)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="Percentage points",
        code="T10Y2Y",
        provider=ProviderType.FRED,
        description="Inclinação da curva de juros dos EUA (10 anos menos 2 anos - indicador de recessão).",
    ),
    "US_CURVE_10Y_3M": IndicatorMeta(
        id="US_CURVE_10Y_3M",
        name="US Yield Curve Slope (10Y - 3M)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="Percentage points",
        code="T10Y3M",
        provider=ProviderType.FRED,
        description="Inclinação da curva de juros dos EUA (10 anos menos 3 meses).",
    ),
    "US_TIPS_10Y_REAL": IndicatorMeta(
        id="US_TIPS_10Y_REAL",
        name="US 10-Year TIPS Real Yield",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="US Treasury",
        primary_metric="% a.a.",
        code="DFII10",
        provider=ProviderType.FRED,
        description="Taxa de juros real do título protegido contra inflação (TIPS 10 anos).",
    ),
    "US_BREAKEVEN_10Y": IndicatorMeta(
        id="US_BREAKEVEN_10Y",
        name="US 10-Year Breakeven Inflation",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RATES,
        frequency=Frequency.DAILY,
        source_entity="Federal Reserve",
        primary_metric="% a.a.",
        code="T10YIE",
        provider=ProviderType.FRED,
        description="Expectativa implícita de inflação de 10 anos no mercado americano.",
    ),

    # =========================================================================
    # INTERNATIONAL - GLOBAL INFLATION & PRICES
    # =========================================================================
    "US_CPI": IndicatorMeta(
        id="US_CPI",
        name="US CPI Headline Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="BLS",
        primary_metric="Index number",
        code="CPIAUCSL",
        provider=ProviderType.FRED,
        description="Índice de Preços ao Consumidor (CPI) de todos os consumidores urbanos dos EUA.",
    ),
    "US_CORE_CPI": IndicatorMeta(
        id="US_CORE_CPI",
        name="US Core CPI Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="BLS",
        primary_metric="Index number",
        code="CPILFESL",
        provider=ProviderType.FRED,
        description="Núcleo do CPI dos EUA excluindo alimentos e energia.",
    ),
    "US_PCE": IndicatorMeta(
        id="US_PCE",
        name="US Headline PCE Price Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="BEA",
        primary_metric="Index number",
        code="PCEPI",
        provider=ProviderType.FRED,
        description="Índice de Preços de Gastos de Consumo Pessoal (PCE) dos EUA.",
    ),
    "US_CORE_PCE": IndicatorMeta(
        id="US_CORE_PCE",
        name="US Core PCE Price Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="BEA",
        primary_metric="Index number",
        code="PCEPILFE",
        provider=ProviderType.FRED,
        description="Núcleo do PCE excluindo alimentos e energia (principal métrica de meta de inflação do Fed).",
    ),
    "US_PPI": IndicatorMeta(
        id="US_PPI",
        name="US Producer Price Index (PPI)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="BLS",
        primary_metric="Index number",
        code="PPIACO",
        provider=ProviderType.FRED,
        description="Índice de Preços ao Produtor de todas as commodities dos EUA.",
    ),
    "EUROZONE_HICP": IndicatorMeta(
        id="EUROZONE_HICP",
        name="Eurozone HICP Inflation Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_INFLATION,
        frequency=Frequency.MONTHLY,
        source_entity="Eurostat",
        primary_metric="Index number",
        code="CP0000EZ19M086NEST",
        provider=ProviderType.FRED,
        description="Índice Harmonizado de Preços no Consumidor (HICP) da Zona do Euro.",
    ),

    # =========================================================================
    # INTERNATIONAL - GLOBAL ACTIVITY, LABOR & MACRO DRIVERS
    # =========================================================================
    "US_REAL_GDP": IndicatorMeta(
        id="US_REAL_GDP",
        name="US Real GDP",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.QUARTERLY,
        source_entity="BEA",
        primary_metric="USD Billions (Chained 2017)",
        code="GDPC1",
        provider=ProviderType.FRED,
        description="Produto Interno Bruto real dos Estados Unidos a preços encadeados.",
    ),
    "US_NOMINAL_GDP": IndicatorMeta(
        id="US_NOMINAL_GDP",
        name="US Nominal GDP",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.QUARTERLY,
        source_entity="BEA",
        primary_metric="USD Billions",
        code="GDP",
        provider=ProviderType.FRED,
        description="Produto Interno Bruto nominal dos Estados Unidos.",
    ),
    "US_NONFARM_PAYROLLS": IndicatorMeta(
        id="US_NONFARM_PAYROLLS",
        name="US Total Nonfarm Payrolls",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BLS",
        primary_metric="Thousand jobs",
        code="PAYEMS",
        provider=ProviderType.FRED,
        description="Emprego total não-agrícola dos Estados Unidos (Nonfarm Payrolls).",
    ),
    "US_UNEMPLOYMENT": IndicatorMeta(
        id="US_UNEMPLOYMENT",
        name="US Unemployment Rate",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="BLS",
        primary_metric="%",
        code="UNRATE",
        provider=ProviderType.FRED,
        description="Taxa de desemprego da economia dos Estados Unidos.",
    ),
    "US_INITIAL_CLAIMS": IndicatorMeta(
        id="US_INITIAL_CLAIMS",
        name="US Initial Jobless Claims",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.DAILY,
        source_entity="Dept of Labor",
        primary_metric="Claims count",
        code="ICSA",
        provider=ProviderType.FRED,
        description="Pedidos iniciais de seguro-desemprego nos Estados Unidos (semanal).",
    ),
    "US_INDUSTRIAL_PROD": IndicatorMeta(
        id="US_INDUSTRIAL_PROD",
        name="US Industrial Production Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="Federal Reserve",
        primary_metric="Index number",
        code="INDPRO",
        provider=ProviderType.FRED,
        description="Índice de Produção Industrial dos Estados Unidos.",
    ),
    "US_RETAIL_SALES": IndicatorMeta(
        id="US_RETAIL_SALES",
        name="US Advance Retail Sales",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="Census Bureau",
        primary_metric="USD Millions",
        code="RSAFS",
        provider=ProviderType.FRED,
        description="Vendas antecipadas no comércio varejista dos EUA.",
    ),
    "US_CONSUMER_SENTIMENT": IndicatorMeta(
        id="US_CONSUMER_SENTIMENT",
        name="UMich Consumer Sentiment",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="Univ of Michigan",
        primary_metric="Index number",
        code="UMCSENT",
        provider=ProviderType.FRED,
        description="Índice de Confiança do Consumidor da Universidade de Michigan.",
    ),
    "US_M2_MONEY_SUPPLY": IndicatorMeta(
        id="US_M2_MONEY_SUPPLY",
        name="US M2 Money Supply",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.MONTHLY,
        source_entity="Federal Reserve",
        primary_metric="USD Billions",
        code="M2SL",
        provider=ProviderType.FRED,
        description="Oferta monetária M2 dos Estados Unidos.",
    ),
    "FED_TOTAL_ASSETS": IndicatorMeta(
        id="FED_TOTAL_ASSETS",
        name="Fed Balance Sheet Total Assets",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_ACTIVITY,
        frequency=Frequency.DAILY,
        source_entity="Federal Reserve",
        primary_metric="USD Millions",
        code="WALCL",
        provider=ProviderType.FRED,
        description="Total de ativos no balanço do Federal Reserve (Quantitative Easing / Tightening).",
    ),

    # =========================================================================
    # INTERNATIONAL - GLOBAL RISK, SPREADS & FX
    # =========================================================================
    "US_HIGH_YIELD_OAS": IndicatorMeta(
        id="US_HIGH_YIELD_OAS",
        name="US High Yield OAS Spread",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="ICE BofA",
        primary_metric="%",
        code="BAMLH0A0HYM2",
        provider=ProviderType.FRED,
        description="ICE BofA US High Yield Index Option-Adjusted Spread (risco de crédito corporativo).",
    ),
    "US_INVEST_GRADE_OAS": IndicatorMeta(
        id="US_INVEST_GRADE_OAS",
        name="US Investment Grade OAS",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="ICE BofA",
        primary_metric="%",
        code="BAMLC0A0CM",
        provider=ProviderType.FRED,
        description="ICE BofA US Corporate Investment Grade OAS.",
    ),
    "VIX": IndicatorMeta(
        id="VIX",
        name="CBOE Volatility Index (VIX)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="CBOE",
        primary_metric="Index number",
        code="VIXCLS",
        provider=ProviderType.FRED,
        description="Índice de volatilidade implícita das opções do S&P 500 (medidor de medo dos mercados).",
    ),
    "US_FINANCIAL_CONDITIONS": IndicatorMeta(
        id="US_FINANCIAL_CONDITIONS",
        name="Chicago Fed NFCI",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="Chicago Fed",
        primary_metric="Index (0 = average)",
        code="NFCI",
        provider=ProviderType.FRED,
        description="National Financial Conditions Index (indicador de aperto das condições financeiras).",
    ),
    "DXY_INDEX": IndicatorMeta(
        id="DXY_INDEX",
        name="US Dollar Index (DXY)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="ICE",
        primary_metric="Index number",
        code="DX-Y.NYB",
        provider=ProviderType.YAHOO,
        description="Índice Dólar DXY contra uma cesta de moedas fortes.",
    ),
    "EUR_USD": IndicatorMeta(
        id="EUR_USD",
        name="EUR/USD Currency Pair",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="FX Market",
        primary_metric="USD per EUR",
        code="EURUSD=X",
        provider=ProviderType.YAHOO,
        description="Taxa de câmbio Euro em dólares americanos.",
    ),
    "USD_JPY": IndicatorMeta(
        id="USD_JPY",
        name="USD/JPY Currency Pair",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="FX Market",
        primary_metric="JPY per USD",
        code="JPY=X",
        provider=ProviderType.YAHOO,
        description="Taxa de câmbio Dólar americano em Ienes japoneses.",
    ),
    "GBP_USD": IndicatorMeta(
        id="GBP_USD",
        name="GBP/USD Currency Pair",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="FX Market",
        primary_metric="USD per GBP",
        code="GBPUSD=X",
        provider=ProviderType.YAHOO,
        description="Taxa de câmbio Libra Esterlina em dólares americanos.",
    ),
    "USD_CNY": IndicatorMeta(
        id="USD_CNY",
        name="USD/CNY Currency Pair",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="FX Market",
        primary_metric="CNY per USD",
        code="CNY=X",
        provider=ProviderType.YAHOO,
        description="Taxa de câmbio Dólar americano em Yuan chinês.",
    ),

    # =========================================================================
    # INTERNATIONAL - COMMODITIES (ENERGY, METALS, AGRICULTURE)
    # =========================================================================
    "COMMODITY_BRENT_OIL": IndicatorMeta(
        id="COMMODITY_BRENT_OIL",
        name="Petróleo Brent",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="ICE",
        primary_metric="USD per barrel",
        code="BZ=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do barril de petróleo Brent.",
    ),
    "COMMODITY_WTI_OIL": IndicatorMeta(
        id="COMMODITY_WTI_OIL",
        name="Petróleo WTI",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="NYMEX",
        primary_metric="USD per barrel",
        code="CL=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do petróleo WTI Light Sweet Crude.",
    ),
    "COMMODITY_NATURAL_GAS": IndicatorMeta(
        id="COMMODITY_NATURAL_GAS",
        name="Gás Natural Henry Hub",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="NYMEX",
        primary_metric="USD per MMBtu",
        code="NG=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do gás natural no mercado norte-americano.",
    ),
    "COMMODITY_GOLD": IndicatorMeta(
        id="COMMODITY_GOLD",
        name="Ouro Futuro (Gold)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="COMEX",
        primary_metric="USD per troy oz",
        code="GC=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro da onça troy de ouro no mercado internacional.",
    ),
    "COMMODITY_SILVER": IndicatorMeta(
        id="COMMODITY_SILVER",
        name="Prata Futura (Silver)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="COMEX",
        primary_metric="USD per troy oz",
        code="SI=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro da prata no mercado internacional.",
    ),
    "COMMODITY_COPPER": IndicatorMeta(
        id="COMMODITY_COPPER",
        name="Cobre Futuro (Copper)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="COMEX",
        primary_metric="USD per pound",
        code="HG=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do cobre de alta qualidade (indicador antecedente de atividade global).",
    ),
    "COMMODITY_SOYBEANS": IndicatorMeta(
        id="COMMODITY_SOYBEANS",
        name="Soja Futura (CBOT)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="CBOT",
        primary_metric="USd per bushel",
        code="ZS=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro da soja na bolsa de Chicago (principal commodity agrícola do Brasil).",
    ),
    "COMMODITY_CORN": IndicatorMeta(
        id="COMMODITY_CORN",
        name="Milho Futuro (CBOT)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="CBOT",
        primary_metric="USd per bushel",
        code="ZC=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do milho na bolsa de Chicago.",
    ),
    "COMMODITY_SUGAR": IndicatorMeta(
        id="COMMODITY_SUGAR",
        name="Açúcar #11 Futuro (ICE)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="ICE",
        primary_metric="USd per pound",
        code="SB=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do açúcar demerara #11.",
    ),
    "COMMODITY_COFFEE": IndicatorMeta(
        id="COMMODITY_COFFEE",
        name="Café Arábica Futuro (ICE)",
        domain=Domain.INTERNATIONAL,
        category=Category.COMMODITIES,
        frequency=Frequency.DAILY,
        source_entity="ICE",
        primary_metric="USd per pound",
        code="KC=F",
        provider=ProviderType.YAHOO,
        description="Preço futuro do café arábica 'C' na bolsa de Nova York.",
    ),

    # =========================================================================
    # INTERNATIONAL - GLOBAL BENCHMARKS & EQUITIES
    # =========================================================================
    "SP500_INDEX": IndicatorMeta(
        id="SP500_INDEX",
        name="S&P 500 Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="S&P Dow Jones",
        primary_metric="Index Points",
        code="^GSPC",
        provider=ProviderType.YAHOO,
        description="Índice Standard & Poor's 500 das maiores ações americanas.",
    ),
    "NASDAQ_100": IndicatorMeta(
        id="NASDAQ_100",
        name="Nasdaq 100 Index",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="Nasdaq",
        primary_metric="Index Points",
        code="^NDX",
        provider=ProviderType.YAHOO,
        description="Índice das 100 maiores empresas de tecnologia e crescimento dos EUA.",
    ),
    "DOW_JONES": IndicatorMeta(
        id="DOW_JONES",
        name="Dow Jones Industrial Average",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="S&P Dow Jones",
        primary_metric="Index Points",
        code="^DJI",
        provider=ProviderType.YAHOO,
        description="Índice Dow Jones Industrial das 30 grandes corporações americanas.",
    ),
    "MSCI_EMERGING_MARKETS": IndicatorMeta(
        id="MSCI_EMERGING_MARKETS",
        name="MSCI Emerging Markets ETF (EEM)",
        domain=Domain.INTERNATIONAL,
        category=Category.GLOBAL_RISK_FX,
        frequency=Frequency.DAILY,
        source_entity="iShares",
        primary_metric="USD per share",
        code="EEM",
        provider=ProviderType.YAHOO,
        description="ETF que replica o índice MSCI de Mercados Emergentes globais.",
    ),
    "IBOVESPA": IndicatorMeta(
        id="IBOVESPA",
        name="Índice Bovespa (IBOV)",
        domain=Domain.NATIONAL,
        category=Category.ECONOMIC_ACTIVITY,
        frequency=Frequency.DAILY,
        source_entity="B3",
        primary_metric="Index Points",
        code="^BVSP",
        provider=ProviderType.YAHOO,
        description="Principal índice de ações da bolsa brasileira (B3).",
    ),
}


class Indicator(str, Enum):
    # Core indicators preserved
    SELIC_OVER = "SELIC_OVER"
    SELIC_META = "SELIC_META"
    CDI = "CDI"
    CDI_DAILY = "CDI_DAILY"
    TR = "TR"
    TLP = "TLP"
    TJLP = "TJLP"
    POUPANCA = "POUPANCA"
    M0_BASE = "M0_BASE"
    M1 = "M1"
    M2 = "M2"
    M3 = "M3"
    M4 = "M4"
    OPER_COMPROMISSADAS = "OPER_COMPROMISSADAS"
    DI_FUTURES = "DI_FUTURES"

    IPCA = "IPCA"
    IPCA_12M = "IPCA_12M"
    IPCA_15 = "IPCA_15"
    IPCA_15_12M = "IPCA_15_12M"
    IPCA_NUCLEO_MS = "IPCA_NUCLEO_MS"
    IPCA_NUCLEO_DP = "IPCA_NUCLEO_DP"
    IPCA_NUCLEO_EX3 = "IPCA_NUCLEO_EX3"
    IPCA_DIFUSAO = "IPCA_DIFUSAO"
    IPCA_LIVRES = "IPCA_LIVRES"
    IPCA_ADMINISTRADOS = "IPCA_ADMINISTRADOS"
    IPCA_SERVICOS = "IPCA_SERVICOS"
    IGP_M = "IGP_M"
    IGP_DI = "IGP_DI"
    IPA_M = "IPA_M"
    INCC_M = "INCC_M"
    IPC_FIPE = "IPC_FIPE"

    IBC_BR = "IBC_BR"
    IBC_BR_RAW = "IBC_BR_RAW"
    PIB_MENSAL_VALOR = "PIB_MENSAL_VALOR"
    PIB_12M_USD = "PIB_12M_USD"
    PROD_INDUSTRIAL_GERAL = "PROD_INDUSTRIAL_GERAL"
    PROD_IND_BENS_CAPITAL = "PROD_IND_BENS_CAPITAL"
    VAREJO_RESTRITO = "VAREJO_RESTRITO"
    VAREJO_AMPLIADO = "VAREJO_AMPLIADO"
    CONF_INDUSTRIA_ICI = "CONF_INDUSTRIA_ICI"
    CONF_CONSUMIDOR_ICC = "CONF_CONSUMIDOR_ICC"
    CONF_SERVICOS_ICS = "CONF_SERVICOS_ICS"
    CONF_COMERCIO_ICOM = "CONF_COMERCIO_ICOM"
    NUCI_FGV = "NUCI_FGV"

    DESEMPREGO_PNADC = "DESEMPREGO_PNADC"
    POP_OCUPADA_PNADC = "POP_OCUPADA_PNADC"
    RENDIMENTO_REAL_HABITUAL = "RENDIMENTO_REAL_HABITUAL"
    MASSA_SALARIAL_REAL = "MASSA_SALARIAL_REAL"
    SALDO_CAGED = "SALDO_CAGED"
    SALARIO_MINIMO = "SALARIO_MINIMO"

    RESULTADO_PRIMARIO_CONSOL = "RESULTADO_PRIMARIO_CONSOL"
    RESULTADO_NOMINAL_CONSOL = "RESULTADO_NOMINAL_CONSOL"
    RESULTADO_PRIMARIO_GOV_CENTRAL = "RESULTADO_PRIMARIO_GOV_CENTRAL"
    DBGG_PIB = "DBGG_PIB"
    DLSP_PIB = "DLSP_PIB"

    CREDITO_TOTAL_SALDO = "CREDITO_TOTAL_SALDO"
    CREDITO_PF_SALDO = "CREDITO_PF_SALDO"
    CREDITO_PJ_SALDO = "CREDITO_PJ_SALDO"
    CONCESSOES_CREDITO = "CONCESSOES_CREDITO"
    TAXA_JUROS_CREDITO_TOTAL = "TAXA_JUROS_CREDITO_TOTAL"
    SPREAD_BANCARIO_TOTAL = "SPREAD_BANCARIO_TOTAL"
    INADIMPLENCIA_TOTAL = "INADIMPLENCIA_TOTAL"

    BALANCA_COMERCIAL_SALDO = "BALANCA_COMERCIAL_SALDO"
    EXPORTACOES_TOTAIS = "EXPORTACOES_TOTAIS"
    IMPORTACOES_TOTAIS = "IMPORTACOES_TOTAIS"
    CURRENT_ACCOUNT = "CURRENT_ACCOUNT"
    INVESTIMENTO_DIRETO_IDP = "INVESTIMENTO_DIRETO_IDP"
    RESERVAS_INTERNACIONAIS = "RESERVAS_INTERNACIONAIS"
    CAMBIO_REER = "CAMBIO_REER"
    USD_BRL = "USD_BRL"
    EUR_BRL = "EUR_BRL"
    EMBI_BRASIL = "EMBI_BRASIL"

    # International indicators
    US_FEDFUNDS = "US_FEDFUNDS"
    US_FEDFUNDS_DAILY = "US_FEDFUNDS_DAILY"
    US_SOFR = "US_SOFR"
    ECB_DEPOSIT_RATE = "ECB_DEPOSIT_RATE"
    US_TREASURY_2Y = "US_TREASURY_2Y"
    US_TREASURY_5Y = "US_TREASURY_5Y"
    US_TREASURY_10Y = "US_TREASURY_10Y"
    US_TREASURY_30Y = "US_TREASURY_30Y"
    US_CURVE_10Y_2Y = "US_CURVE_10Y_2Y"
    US_CURVE_10Y_3M = "US_CURVE_10Y_3M"
    US_TIPS_10Y_REAL = "US_TIPS_10Y_REAL"
    US_BREAKEVEN_10Y = "US_BREAKEVEN_10Y"

    US_CPI = "US_CPI"
    US_CORE_CPI = "US_CORE_CPI"
    US_PCE = "US_PCE"
    US_CORE_PCE = "US_CORE_PCE"
    US_PPI = "US_PPI"
    EUROZONE_HICP = "EUROZONE_HICP"

    US_REAL_GDP = "US_REAL_GDP"
    US_NOMINAL_GDP = "US_NOMINAL_GDP"
    US_NONFARM_PAYROLLS = "US_NONFARM_PAYROLLS"
    US_UNEMPLOYMENT = "US_UNEMPLOYMENT"
    US_INITIAL_CLAIMS = "US_INITIAL_CLAIMS"
    US_INDUSTRIAL_PROD = "US_INDUSTRIAL_PROD"
    US_RETAIL_SALES = "US_RETAIL_SALES"
    US_CONSUMER_SENTIMENT = "US_CONSUMER_SENTIMENT"
    US_M2_MONEY_SUPPLY = "US_M2_MONEY_SUPPLY"
    FED_TOTAL_ASSETS = "FED_TOTAL_ASSETS"

    US_HIGH_YIELD_OAS = "US_HIGH_YIELD_OAS"
    US_INVEST_GRADE_OAS = "US_INVEST_GRADE_OAS"
    VIX = "VIX"
    US_FINANCIAL_CONDITIONS = "US_FINANCIAL_CONDITIONS"
    DXY_INDEX = "DXY_INDEX"
    EUR_USD = "EUR_USD"
    USD_JPY = "USD_JPY"
    GBP_USD = "GBP_USD"
    USD_CNY = "USD_CNY"

    COMMODITY_BRENT_OIL = "COMMODITY_BRENT_OIL"
    COMMODITY_WTI_OIL = "COMMODITY_WTI_OIL"
    COMMODITY_NATURAL_GAS = "COMMODITY_NATURAL_GAS"
    COMMODITY_GOLD = "COMMODITY_GOLD"
    COMMODITY_SILVER = "COMMODITY_SILVER"
    COMMODITY_COPPER = "COMMODITY_COPPER"
    COMMODITY_SOYBEANS = "COMMODITY_SOYBEANS"
    COMMODITY_CORN = "COMMODITY_CORN"
    COMMODITY_SUGAR = "COMMODITY_SUGAR"
    COMMODITY_COFFEE = "COMMODITY_COFFEE"

    SP500_INDEX = "SP500_INDEX"
    NASDAQ_100 = "NASDAQ_100"
    DOW_JONES = "DOW_JONES"
    MSCI_EMERGING_MARKETS = "MSCI_EMERGING_MARKETS"
    IBOVESPA = "IBOVESPA"


class DataCatalog:
    """Catalog helper to discover, search, filter, and inspect macroeconomic indicators."""

    @staticmethod
    def get(indicator: Indicator | str) -> IndicatorMeta:
        key = indicator.value if isinstance(indicator, Indicator) else str(indicator).upper()
        if key not in INDICATORS:
            raise KeyError(f"Unknown indicator '{indicator}'. Available keys: {len(INDICATORS)}")
        return INDICATORS[key]

    @staticmethod
    def list_all() -> List[IndicatorMeta]:
        return list(INDICATORS.values())

    @staticmethod
    def list_national() -> List[IndicatorMeta]:
        """Return all Brazilian national macroeconomic series."""
        return [m for m in INDICATORS.values() if m.domain == Domain.NATIONAL]

    @staticmethod
    def list_international() -> List[IndicatorMeta]:
        """Return all global/international macroeconomic series."""
        return [m for m in INDICATORS.values() if m.domain == Domain.INTERNATIONAL]

    @staticmethod
    def list_by_category(category: Category | str) -> List[IndicatorMeta]:
        """Filter series by category."""
        cat_val = category.value if isinstance(category, Category) else str(category)
        return [m for m in INDICATORS.values() if m.category.value.lower() == cat_val.lower()]

    @staticmethod
    def search(query: str) -> List[IndicatorMeta]:
        """Search indicators by name, code, category, or description."""
        q = query.lower()
        return [
            m for m in INDICATORS.values()
            if q in m.name.lower() or q in m.id.lower() or q in m.code.lower() or q in m.description.lower()
        ]

    @staticmethod
    def to_dataframe(
        domain: Optional[Domain | str] = None,
        category: Optional[Category | str] = None,
        library: str = "pandas",
    ):
        """Export catalog as a Pandas or Polars DataFrame with optional domain/category filtering."""
        if domain in ("pandas", "polars"):
            library = domain
            domain = None

        items = list(INDICATORS.values())
        if domain:
            dom_str = domain.value if isinstance(domain, Domain) else str(domain).capitalize()
            items = [m for m in items if m.domain.value.lower() == dom_str.lower()]
        if category:
            cat_str = category.value if isinstance(category, Category) else str(category)
            items = [m for m in items if m.category.value.lower() == cat_str.lower()]

        records = [
            {
                "Indicator": m.name,
                "Key": m.id,
                "Domain": m.domain.value,
                "Category": m.category.value,
                "Frequency": m.frequency.value,
                "Source Entity": m.source_entity,
                "Primary Metric / Unit": m.primary_metric,
                "Code": m.code,
                "Provider": m.provider.value,
            }
            for m in items
        ]
        if library == "polars":
            import polars as pl
            return pl.DataFrame(records)
        import pandas as pd
        return pd.DataFrame(records)
