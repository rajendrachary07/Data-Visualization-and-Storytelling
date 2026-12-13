from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

ROOT=Path(__file__).resolve().parent
(DATA:=ROOT/'data').mkdir(exist_ok=True); (CH:=ROOT/'charts').mkdir(exist_ok=True); (REP:=ROOT/'report').mkdir(exist_ok=True)
rng=np.random.default_rng(42)
n=3200
regions=np.array(['West','East','Central','South'])
categories=np.array(['Technology','Furniture','Office Supplies'])
subcats={'Technology':['Phones','Accessories','Machines'],'Furniture':['Chairs','Tables','Bookcases','Furnishings'],'Office Supplies':['Binders','Storage','Paper','Appliances','Art','Labels','Envelopes']}
cat=rng.choice(categories,n,p=[.30,.28,.42]); sub=[rng.choice(subcats[c]) for c in cat]
base_price={'Phones':260,'Accessories':75,'Machines':480,'Chairs':210,'Tables':280,'Bookcases':190,'Furnishings':65,'Binders':35,'Storage':120,'Paper':24,'Appliances':170,'Art':28,'Labels':18,'Envelopes':22}
price=np.array([base_price[s] for s in sub])*rng.lognormal(0,.48,n)
qty=rng.integers(1,8,n); sales=price*qty
# discount rates deliberately include a tail of deep discounts
# broad retail-like discount distribution
discount=rng.choice([0,.05,.10,.15,.20,.30,.40,.50,.60,.70,.80],n,p=[.20,.06,.12,.10,.24,.10,.06,.05,.03,.02,.02])
region=rng.choice(regions,n,p=[.30,.25,.22,.23]); segment=rng.choice(['Consumer','Corporate','Home Office'],n,p=[.52,.30,.18])
ship=rng.choice(['Standard Class','Second Class','First Class','Same Day'],n,p=[.58,.20,.16,.06])
start=pd.Timestamp('2023-01-01'); days=rng.integers(0,1095,n); dates=start+pd.to_timedelta(days,unit='D')
# Profit margin decreases with discount; some categories carry different baseline margins
margin_base=np.select([cat=='Technology',cat=='Furniture',cat=='Office Supplies'],[.24,.18,.29],default=.22)
profit=sales*(margin_base - discount*0.95 + rng.normal(0,.055,n))
# keep plausible variation, including loss-making high-discount transactions
profit=np.round(profit,2); sales=np.round(sales,2)
df=pd.DataFrame({'Order ID':[f'ORD-{i:05d}' for i in range(1,n+1)],'Order Date':dates,'Ship Mode':ship,'Segment':segment,'Region':region,'Category':cat,'Sub-Category':sub,'Sales':sales,'Quantity':qty,'Discount':discount,'Profit':profit})
df['Order Date']=pd.to_datetime(df['Order Date'])
df.to_csv(DATA/'retail_sales_sample.csv',index=False,date_format='%Y-%m-%d')
# Clean and derive
raw=pd.read_csv(DATA/'retail_sales_sample.csv',parse_dates=['Order Date'])
clean=raw.drop_duplicates().dropna(subset=['Order Date','Sales','Profit']).copy()
clean['Year']=clean['Order Date'].dt.year; clean['Month']=clean['Order Date'].dt.to_period('M').dt.to_timestamp(); clean['Profit Margin']=np.where(clean.Sales!=0,clean.Profit/clean.Sales,0)
clean.to_csv(DATA/'retail_sales_cleaned.csv',index=False,date_format='%Y-%m-%d')
# KPI and aggregations
sales_total=clean.Sales.sum(); profit_total=clean.Profit.sum(); margin=profit_total/sales_total; orders=clean['Order ID'].nunique(); avg_order=sales_total/orders; qty_total=clean.Quantity.sum(); loss_share=(clean.Profit<0).mean()
bycat=clean.groupby('Category').agg(Sales=('Sales','sum'),Profit=('Profit','sum')).sort_values('Sales',ascending=False)
byregion=clean.groupby('Region').agg(Sales=('Sales','sum'),Profit=('Profit','sum')).sort_values('Profit',ascending=False)
monthly=clean.groupby('Month').agg(Sales=('Sales','sum'),Profit=('Profit','sum'))
bydiscount=clean.assign(DiscountBand=pd.cut(clean.Discount,[-.001,.001,.10,.20,.30,.50,1],labels=['0%','1–10%','11–20%','21–30%','31–50%','>50%'])).groupby('DiscountBand',observed=False).agg(Profit=('Profit','sum'),Sales=('Sales','sum'),Rows=('Profit','size'))
subprofit=clean.groupby('Sub-Category').Profit.sum().sort_values()
# chart style
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titleweight':'bold','axes.spines.top':False,'axes.spines.right':False,'figure.facecolor':'white','axes.facecolor':'white'})
def save(name): plt.tight_layout(); plt.savefig(CH/name,dpi=180,bbox_inches='tight'); plt.close()
# 1 category sales/profit
fig,ax=plt.subplots(figsize=(8,4.2)); x=np.arange(len(bycat)); w=.36
ax.bar(x-w/2,bycat.Sales,w,label='Sales'); ax.bar(x+w/2,bycat.Profit,w,label='Profit'); ax.set_xticks(x,bycat.index); ax.set_ylabel('Amount ($)'); ax.set_title('Revenue and profit by product category'); ax.legend(frameon=False); ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f'${v/1000:.0f}k')); save('01_category_sales_profit.png')
# 2 monthly sales
fig,ax=plt.subplots(figsize=(8,4.2)); ax.plot(monthly.index,monthly.Sales,linewidth=2); ax.set_title('Monthly sales trend (2023–2025)'); ax.set_ylabel('Sales ($)'); ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f'${v/1000:.0f}k')); ax.grid(axis='y',alpha=.2); save('02_monthly_sales_trend.png')
# 3 region profit
fig,ax=plt.subplots(figsize=(8,4.2)); vals=byregion.sort_values('Profit'); ax.barh(vals.index,vals.Profit); ax.set_title('Profit contribution by region'); ax.set_xlabel('Profit ($)'); ax.xaxis.set_major_formatter(FuncFormatter(lambda v,p:f'${v/1000:.0f}k')); ax.axvline(0,color='black',lw=.8); save('03_region_profit.png')
# 4 discount average profit per transaction
fig,ax=plt.subplots(figsize=(8,4.2)); avg=clean.assign(DiscountBand=pd.cut(clean.Discount,[-.001,.001,.10,.20,.30,.50,1],labels=['0%','1–10%','11–20%','21–30%','31–50%','>50%'])).groupby('DiscountBand',observed=False).Profit.mean(); ax.bar(avg.index.astype(str),avg.values); ax.set_title('Average profit per transaction by discount band'); ax.set_ylabel('Average profit ($)'); ax.axhline(0,color='black',lw=.8); save('04_discount_profit.png')
# 5 subcategory profit bottom/top
fig,ax=plt.subplots(figsize=(8,5)); sp=subprofit; ax.barh(sp.index,sp.values); ax.set_title('Profit by sub-category: loss and gain areas'); ax.set_xlabel('Total profit ($)'); ax.axvline(0,color='black',lw=.8); save('05_subcategory_profit.png')
# 6 segment sales/profit
seg=clean.groupby('Segment').agg(Sales=('Sales','sum'),Profit=('Profit','sum'))
fig,ax=plt.subplots(figsize=(8,4.2)); x=np.arange(len(seg)); ax.bar(x-.18,seg.Sales,.36,label='Sales'); ax.bar(x+.18,seg.Profit,.36,label='Profit'); ax.set_xticks(x,seg.index); ax.set_title('Sales and profit by customer segment'); ax.set_ylabel('Amount ($)'); ax.yaxis.set_major_formatter(FuncFormatter(lambda v,p:f'${v/1000:.0f}k')); ax.legend(frameon=False); save('06_segment_performance.png')
# insights
bestcat=bycat.index[0]; bestregion=byregion.index[0]; worstsub=subprofit.index[0]; bestsub=subprofit.index[-1]
loss_discount=clean.loc[clean.Discount>=.3,'Profit'].mean(); low_discount=clean.loc[clean.Discount<=.1,'Profit'].mean()
# Write analysis script
(ROOT/'analysis.py').write_text('''"""Reproducible analysis for the Task 2 retail sales storytelling project."""\nfrom pathlib import Path\nimport pandas as pd\nROOT=Path(__file__).resolve().parent\ndf=pd.read_csv(ROOT/"data/retail_sales_sample.csv",parse_dates=["Order Date"])\nprint("Rows and columns:",df.shape)\nprint("Missing values:\\n",df.isna().sum())\nprint("Duplicate rows:",df.duplicated().sum())\ndf=df.drop_duplicates().dropna(subset=["Order Date","Sales","Profit"]).copy()\ndf["Profit Margin"]=df["Profit"].div(df["Sales"].replace(0,pd.NA)).fillna(0)\ndf["Year"]=df["Order Date"].dt.year\nprint("\\nKEY PERFORMANCE INDICATORS")\nprint(f"Total sales: ${df.Sales.sum():,.2f}")\nprint(f"Total profit: ${df.Profit.sum():,.2f}")\nprint(f"Profit margin: {df.Profit.sum()/df.Sales.sum():.2%}")\nprint(f"Orders: {df['Order ID'].nunique():,}")\nprint("\\nSales and profit by category:\\n",df.groupby("Category")[["Sales","Profit"]].sum().round(2))\nprint("\\nProfit by region:\\n",df.groupby("Region").Profit.sum().sort_values(ascending=False).round(2))\nprint("\\nProfit by sub-category:\\n",df.groupby("Sub-Category").Profit.sum().sort_values().round(2))\n''',encoding='utf-8')
(ROOT/'requirements.txt').write_text('pandas>=2.0\nnumpy>=1.24\nmatplotlib>=3.7\nreportlab>=4.0\n',encoding='utf-8')
# report
styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name='Cover',parent=styles['Title'],fontSize=25,leading=30,textColor=colors.HexColor('#17324D'),spaceAfter=12)); styles.add(ParagraphStyle(name='H1x',parent=styles['Heading1'],textColor=colors.HexColor('#17324D'),spaceBefore=10,spaceAfter=8)); styles.add(ParagraphStyle(name='Bodyx',parent=styles['BodyText'],fontSize=9.5,leading=14,spaceAfter=7)); styles.add(ParagraphStyle(name='Smallx',parent=styles['BodyText'],fontSize=8,leading=11,textColor=colors.HexColor('#555555')))
pdf=REP/'Task2_Data_Visualization_Storytelling_Report.pdf'; doc=SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=40,bottomMargin=40)
story=[]
story += [Spacer(1,35),Paragraph('RETAIL SALES<br/>DATA STORY',styles['Cover']),Paragraph('Task 2 — Data Visualization and Storytelling',styles['Heading2']),Spacer(1,12),Paragraph('A business-focused analysis of a simulated retail transaction dataset covering January 2023 to December 2025.',styles['Bodyx']),Spacer(1,20)]
kpi_data=[['KPI','Result'],['Total sales',f'${sales_total:,.2f}'],['Total profit',f'${profit_total:,.2f}'],['Profit margin',f'{margin:.1%}'],['Orders / transaction rows',f'{orders:,} / {len(clean):,}'],['Units sold',f'{qty_total:,}'],['Loss-making transactions',f'{loss_share:.1%}']]
t=Table(kpi_data,colWidths=[230,180]); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#17324D')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#D6DEE6')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F2F6FA')]),('PADDING',(0,0),(-1,-1),7)])); story += [t,Spacer(1,18),Paragraph('Executive story',styles['H1x']),Paragraph(f'The dataset records ${sales_total:,.0f} in sales and ${profit_total:,.0f} in profit, for a {margin:.1%} overall profit margin. {bestcat} is the largest sales category, while {bestregion} leads regional profit. Discounting deserves attention: transactions receiving discounts of 30% or more average ${loss_discount:,.2f} profit, compared with ${low_discount:,.2f} for discounts of 10% or less. This is an association in this sample, not proof that discounts alone cause losses.',styles['Bodyx']),Paragraph('Dataset and method',styles['H1x']),Paragraph(f'The project uses {len(raw):,} generated transaction rows with order date, category, sub-category, sales, quantity, discount, profit, region, customer segment, and shipping mode. The dataset is simulated for learning and demonstration; it is not company-confidential or actual business data. A reproducible random seed (42) is used. Data checks include missing values, duplicate rows, date parsing, and calculated profit margin.',styles['Bodyx']),PageBreak()]
for title,fn,desc in [
('1. Category performance','01_category_sales_profit.png',f'{bestcat} contributes the largest sales volume. Compare revenue with profit rather than assuming the highest-revenue category is automatically the most profitable.'),
('2. Sales over time','02_monthly_sales_trend.png','The monthly line chart reveals peaks and slower periods. Use this view to plan inventory, staffing, and campaign timing; confirm unusual spikes before acting.'),
('3. Regional profitability','03_region_profit.png',f'{bestregion} is the strongest region by total profit in this sample. Regional results should be reviewed alongside sales volume and product mix.'),
('4. Discount and profit','04_discount_profit.png','Average profit per transaction generally weakens at deeper discount bands in this generated sample. Test discount limits by product and margin rather than applying one blanket rule.'),
('5. Sub-category winners and risks','05_subcategory_profit.png',f'{worstsub} has the lowest total profit and {bestsub} the highest. Review pricing, cost, returns, and discount policy in low-performing sub-categories.'),
('6. Customer segment mix','06_segment_performance.png','The segment comparison shows both sales and profit. Prioritize segments that combine scale with healthy margins; avoid judging performance on revenue alone.')]:
    story += [Paragraph(title,styles['H1x']),Image(str(CH/fn),width=6.8*inch,height=(3.55 if 'subcategory' not in fn else 4.0)*inch),Paragraph(desc,styles['Bodyx']),Spacer(1,6)]
story += [PageBreak(),Paragraph('Business recommendations',styles['H1x'])]
for x in [f'1. Review discount approvals: compare profit by discount band and pilot approval thresholds for discounts above 20%.',f'2. Investigate {worstsub}: examine product costs, pricing, and discount mix before changing the assortment.',f'3. Replicate effective practices from {bestregion}: compare its category and segment mix with lower-profit regions.',f'4. Plan from monthly demand: use the sales trend to support inventory and campaign planning, validating seasonality over additional years.',f'5. Track a balanced KPI set: sales, profit, profit margin, order count, units, and loss-making transaction share.']:
    story.append(Paragraph(x,styles['Bodyx']))
story += [Paragraph('Limitations',styles['H1x']),Paragraph('This is a simulated dataset created for an educational portfolio task. Results demonstrate an analytical workflow and must not be represented as findings about a real retailer. The generated data has no validated costs, returns, customer-level identifiers, or external market context. Correlation and group differences do not establish causation.',styles['Bodyx']),Paragraph('Conclusion',styles['H1x']),Paragraph('A useful sales dashboard should explain not only how much the business sells, but where profit is created or lost and what action should follow. The strongest story here is to balance growth with margin discipline, especially when reviewing deep discounts and low-profit product groups.',styles['Bodyx']),Spacer(1,10),Paragraph('Prepared as an educational Data Analytics Internship Task 2 project. Dataset: simulated retail sales; period: 2023–2025.',styles['Smallx'])]
doc.build(story)
# README
readme=f'''# Retail Sales Data Visualization & Storytelling — Task 2\n\n## Project objective\nCreate clear visualizations that tell a business story from sales data, identify performance patterns, and recommend practical actions. This project follows the internship Task 2 brief: choose appropriate charts, reduce clutter, highlight takeaways, add context, and focus on business insights.\n\n## Important dataset note\n`data/retail_sales_sample.csv` is a **simulated educational dataset** generated with a fixed random seed. It is not real company data. The project uses the brief's allowance to select any sales dataset.\n\n## Files\n- `data/retail_sales_sample.csv` — original generated sample data (3,200 rows).\n- `data/retail_sales_cleaned.csv` — cleaned data with derived Year, Month, and Profit Margin columns.\n- `analysis.py` — reproducible data-quality checks and KPI/category/region analysis.\n- `charts/` — six visualization PNGs.\n- `report/Task2_Data_Visualization_Storytelling_Report.pdf` — finished visual report.\n- `build_project.py` — script that recreates the dataset, charts, and report.\n\n## Tools\nPython, pandas, NumPy, Matplotlib, ReportLab. The PDF is the primary deliverable. You can also import the CSV into Power BI Desktop to recreate the visuals as an interactive dashboard.\n\n## How to run\n1. Install Python 3.10 or later.\n2. Open a terminal in this repository folder.\n3. Install dependencies: `pip install -r requirements.txt`\n4. Rebuild all outputs: `python build_project.py`\n5. Run the analysis summary: `python analysis.py`\n\n## Analysis workflow\n1. Load and inspect the CSV.\n2. Check missing values and duplicate rows.\n3. Parse order dates and derive Year, Month, and Profit Margin.\n4. Calculate sales, profit, profit margin, order count, units, and loss-making transaction share.\n5. Compare category, region, month, discount band, sub-category, and segment performance.\n6. Communicate findings and recommendations in the PDF report.\n\n## Key findings from this generated sample\n- Total sales: **${sales_total:,.2f}**\n- Total profit: **${profit_total:,.2f}**\n- Profit margin: **{margin:.1%}**\n- Largest sales category: **{bestcat}**\n- Highest-profit region: **{bestregion}**\n- Lowest-profit sub-category: **{worstsub}**\n\nThese values describe only the simulated dataset and may be regenerated by running `build_project.py`.\n\n## Power BI recreation (optional)\n1. Open Power BI Desktop and select **Get data → Text/CSV**.\n2. Select `data/retail_sales_cleaned.csv` and load it.\n3. Create Card visuals for Sales, Profit, Profit Margin, and Order Count.\n4. Create a clustered column chart: Axis = Category; Values = Sales and Profit.\n5. Create a line chart: Axis = Month; Values = Sales.\n6. Create a bar chart: Axis = Region; Values = Profit.\n7. Create a column chart: Axis = Discount; Values = Profit (or use a discount band column).\n8. Add slicers for Year, Region, and Category.\n9. Keep titles descriptive and show currency/percentage formats.\n10. Export the report to PDF or capture dashboard screenshots if required.\n\n## Author\nPrepared for a Data Analytics Internship — Task 2: Data Visualization and Storytelling.\n'''
(ROOT/'README.md').write_text(readme,encoding='utf-8')
# data dictionary
(ROOT/'DATA_DICTIONARY.md').write_text('''# Data dictionary\n\n| Column | Description |\n|---|---|\n| Order ID | Unique generated transaction identifier |\n| Order Date | Transaction date (2023–2025) |\n| Ship Mode | Shipping service category |\n| Segment | Consumer, Corporate, or Home Office |\n| Region | Sales region: West, East, Central, South |\n| Category | Technology, Furniture, or Office Supplies |\n| Sub-Category | Product grouping within category |\n| Sales | Simulated line-item revenue in USD |\n| Quantity | Units in the transaction line |\n| Discount | Discount rate from 0 to 0.80 |\n| Profit | Simulated line-item profit in USD; may be negative |\n| Year / Month | Derived order-date fields in cleaned file |\n| Profit Margin | Derived Profit divided by Sales |\n\nAll records are simulated for educational use.\n''',encoding='utf-8')
print('ROWS',len(clean),'SALES',sales_total,'PROFIT',profit_total,'MARGIN',margin,'BESTCAT',bestcat,'BESTREGION',bestregion,'WORSTSUB',worstsub)
