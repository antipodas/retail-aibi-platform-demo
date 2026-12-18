CREATE OR REPLACE VIEW solaris_retail_demo.governance.mv_sales_performance
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Solaris Retail, governed sales performance semantic model. One metric, every surface: dashboard, Genie, Excel, alert."
source: solaris_retail_demo.retail_bigquery_erp.fact_sales
joins:
  - name: st
    source: solaris_retail_demo.store_oracle_erp.dim_store
    on: source.store_id = st.store_id
  - name: pr
    source: solaris_retail_demo.product_sqlserver_mdm.dim_product
    on: source.product_id = pr.product_id
  - name: cal
    source: solaris_retail_demo.calendar_gcs.dim_calendar
    on: source.date_key = cal.date_key
dimensions:
  - name: Date
    expr: source.date_key
    synonyms: ["data", "dia", "day", "date"]
  - name: Year
    expr: cal.year
    synonyms: ["ano", "year"]
  - name: Quarter
    expr: cal.quarter
    synonyms: ["trimestre", "quarter"]
  - name: Month
    expr: DATE_TRUNC('MONTH', source.date_key)
    synonyms: ["mes", "month"]
  - name: Region
    expr: st.region
    synonyms: ["regiao", "region", "zona"]
  - name: City
    expr: st.city
    synonyms: ["cidade", "city"]
  - name: Store
    expr: st.store_name
    synonyms: ["loja", "store", "shop"]
  - name: Store Format
    expr: st.format
    synonyms: ["formato", "format"]
  - name: Category
    expr: pr.category
    synonyms: ["categoria", "category"]
  - name: Brand
    expr: pr.brand
    synonyms: ["marca", "brand"]
  - name: Is Organic
    expr: pr.is_organic
    synonyms: ["organico", "bio", "organic"]
measures:
  - name: Net Revenue
    expr: SUM(source.units_sold * source.unit_price)
    synonyms: ["receita", "vendas", "net revenue", "sales", "revenue", "faturacao"]
  - name: Units Sold
    expr: SUM(source.units_sold)
    synonyms: ["unidades", "units", "quantidade", "volume"]
  - name: Margin Value
    expr: SUM(source.units_sold * source.unit_price * source.margin_pct)
    synonyms: ["margem", "margin", "gross margin"]
  - name: Margin Pct
    expr: SUM(source.units_sold * source.unit_price * source.margin_pct) / NULLIF(SUM(source.units_sold * source.unit_price), 0)
    synonyms: ["margem percentual", "margin percent"]
  - name: Avg Unit Price
    expr: SUM(source.units_sold * source.unit_price) / NULLIF(SUM(source.units_sold), 0)
    synonyms: ["preco medio", "average price"]
  - name: Basket Lines
    expr: COUNT(1)
    synonyms: ["linhas", "transactions"]
$$;
