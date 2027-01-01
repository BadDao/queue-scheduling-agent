"""Build the final research report from frozen evidence, with no handwritten metrics."""
from pathlib import Path
import json,os,statistics
from xml.sax.saxutils import escape
from reportlab.graphics.shapes import Drawing,String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics import renderSVG
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,PageBreak,Image

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'docs';OUT.mkdir(exist_ok=True)
DATA=json.loads((ROOT/'results/aggregate.json').read_text())
EXEC=json.loads((ROOT/'results/execution.json').read_text())
NAMES={'stationary':'平稳','burst':'突发','drift':'用户分布变化','noisy':'估计不准','batch':'成批到达'}
LABEL={'fifo':'FIFO','short':'短任务优先','hrrn':'HRRN','fair':'租户补偿','v1':'V1','v2':'V2','v3':'V3','v3_no_calibration':'V3去校准','v3_no_guard':'V3去保护'}
def get(s,m='v3',phase='test',load=.88):return next(x for x in DATA if (x['phase'],x['scenario'],x['load'],x['method'])==(phase,s,load,m))
figdir=OUT/'figures';figdir.mkdir(exist_ok=True)
pdfmetrics.registerFont(TTFont('CJK',os.environ.get('TAIL_CJK_FONT','C:/Windows/Fonts/simhei.ttf')))
def chart(methods,field,title):
    d=Drawing(490,210);b=VerticalBarChart();b.x=45;b.y=40;b.width=420;b.height=140
    b.data=[[field(get(s,m)) for s in NAMES] for m in methods];b.categoryAxis.categoryNames=list(NAMES.values())
    b.categoryAxis.labels.fontSize=8;b.categoryAxis.labels.fontName='CJK';b.valueAxis.labels.fontSize=8
    for i,col in enumerate(['#677d8f','#008995','#c18044']):b.bars[i].fillColor=colors.HexColor(col)
    d.add(b);d.add(String(45,195,title,fontName='CJK',fontSize=10));d.add(String(45,10,'各组柱从左到右：'+' / '.join(methods),fontName='CJK',fontSize=9))
    return d
risk_chart=chart(['v1','v2','v3'],lambda r:r['paired_improvement_percent'],'相对FIFO的尾风险改善（%），正数更好')
guard_chart=chart(['v2','v3'],lambda r:100*r['guard_fraction'],'被等待保护接管的派发比例（%）')
renderSVG.drawToFile(risk_chart,str(figdir/'risk.svg'));renderSVG.drawToFile(guard_chart,str(figdir/'guard.svg'))
font=os.environ.get('TAIL_CJK_FONT','C:/Windows/Fonts/simhei.ttf');pdfmetrics.registerFont(TTFont('CJK',font))
ST={k:ParagraphStyle(k,fontName='CJK',fontSize=size,leading=lead,spaceAfter=9,wordWrap='CJK',textColor=colors.HexColor(color)) for k,size,lead,color in [('title',19,28,'#123047'),('h',12,19,'#087f8c'),('body',11,19,'#182a36'),('small',9,14,'#526676')]}
def p(t,k='body'):return Paragraph(escape(str(t)),ST[k])
story=[]
def page(title,*paragraphs):
    if story:story.append(PageBreak())
    story.append(p(title,'title'))
    for t in paragraphs:story.append(p(t))
def table(rows,widths):
    t=Table([[p(c,'small') for c in row] for row in rows],colWidths=widths,repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6eff3')),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cddce3')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(t)
page('延迟反馈下的多用户队列调度','期末研究报告｜在线校准、队列推演与等待保护｜2026年12月2日',
'研究问题：真实处理耗时未知、请求随机到达时，智能体能否根据完成反馈和当前队列，改善最慢请求的响应，同时控制长任务等待与用户差异？',
'本次从期中的规则选择型V1/V2推进到模型辅助V3。V3学习每个用户的耗时校准系数，在有限可见队列中推演四条规则，以预测尾风险选择规则，再加入随任务尺度变化的等待保护。它是本项目提出并实现的组合启发式，不主张首次提出这些已有思想。',
f'新增{EXEC["runs"]}次实验，涉及{EXEC["requests"]:,}条请求记录。包含9种方法、5类到达/估计环境、独立测试种子、两项组件消融和两个新负载水平。全部运行通过调度不变量检查，保存45份完整轨迹。',
'主要结论：V3改善了部分V2的不足，但没有建立相对FIFO的稳定尾风险优势。拥塞场景中保护接管大量派发，使学习/推演的收益受到限制；较平稳场景中平均表现与尾风险可能分离。校准组件在当前数据下也未呈现稳定正收益。',
'数学部分给出“同批到达、单服务器、真实服务已知”条件下短任务优先的尾风险最优性证明，并枚举5040个排列核验。这是受限特例与解释工具，不是一般在线多通道问题的解。')
page('1｜模型、目标与研究问题',
'三个用户共享四个相同处理通道；请求一旦开始就不能暂停换人。系统有空闲通道且队列非空时就派发，称为非空闲服务。每项请求具有到达时间a、用户u、公开估计e和模拟器私有的实际服务s。',
'开始时间b、完成时间c满足：等待W=b-a；响应T=c-a=W+s。智能体只接收Visible对象，内含编号、到达时间、用户和估计；完成后才能看到已实现的处理时间。正在执行请求只公开其身份和开始时间，不公开真实完成时刻。',
'主要指标为CVaR95，即最慢5%响应的平均值；另报告平均响应、最大等待和组间差异F。F先按用户求T/max(e,1)的均值，再取最大/最小；它是组间代理，不保证每个个体公平。',
'拟研究的约束问题：在因果、不可抢占、多通道的可行策略中降低尾风险，同时控制等待和用户差异。当前算法以启发式保护代替硬约束，未证明一般可行性、最优性或稳定性。',
'时间均为抽象单位，不是微秒。数据由合成生成器产生，未进行真实SSD硬件验收。')
page('2｜从期中负结果提出可检验假设',
'期中V1按完成响应给工具评分，每32次派发选择一次工具；回报为1-min(1,(T/40)^2)。这在T达到40后完全饱和，难以区分很慢与极慢。V2引入512条近期反馈和固定阈值30的等待保护，但突发环境下接近FIFO。',
'另有此前640次任务比例实验，开发筛选后以16个新种子确认，仍未建立V2尾风险优势。这里将该负结果作为动机，期末不继续通过筛选任务比例争取好看的结果。',
'假设H1：直接预测不同规则的队列后果，比饱和逐请求回报更贴近尾风险。H2：完成反馈能改善处理时间估计，进而改善推演。H3：固定保护可能掩盖工具选择，改变或移除保护可暴露其作用。',
'本实验冻结参数、报告全部条件。H1通过V3与V2及固定规则比较；H2通过去校准版比较；H3通过去保护版与保护占比检查。组件对照不等于所有交互项的完整因果分解。')
story.append(guard_chart)
page('3｜V3的自主运行闭环',
'第一步观察：接收已到达的待处理请求和已完成请求反馈；更新每个用户的校准系数。第二步计划：每16次派发，从最老24项与预计最短8项的并集中建立有限推演队列。',
'第三步评估：分别用FIFO、预计短任务优先、HRRN和租户补偿排完整个推演队列，计算预测响应的CVaR95加0.15倍均值。分数最低的规则用于下一阶段派发。',
'第四步保护：实际每次派发前都检查最老请求。如果等待超过max(30,4×当前待处理请求预测耗时的中位数)，优先派发最老请求。完成后再次校准，形成观察—建模—推演—执行—反馈循环。',
'这不是语言模型聊天助手。自主性来自每轮自己接收状态、比较动作并根据反馈修正模型。V1是基于历史工具回报选择，V3是基于预测队列后果选择。',
'计划记录包含实际队列长度、推演规模、四个分数、选择规则和三个校准系数，可用traces中的events字段逐轮检查。')
page('4｜关键公式、信息边界与计算代价',
'校准：对完成请求计算s/e，截断到[0.25,4]，对应用户系数更新为0.9×旧值+0.1×截断比率。预测耗时为max(0.1,e×系数)。截断降低极端观测的冲击，同时可能低估真实长尾。',
'运行中任务的预测剩余量为max(0.1,预测总耗时-已运行时长)。它不读取真实完成时间，但对已超过预测值的长任务可能过于乐观。',
'推演目标J=CVaR95(预测响应)+0.15×平均预测响应。预测使用当前有限队列，忽略未来到达。风险目标在推演中不再按40截断，但仍不等于对真实全程CVaR的精确优化。',
'有限队列最多32项，四条规则逐项模拟。朴素实现每次计划约O(4×32²)，真实选请求仍需扫描完整队列；保护中位数额外需要排序。算法内存和时间均高于FIFO，必须和性能收益一起报告。',
'已包含FIFO候选不代表实际表现至少等于FIFO：预测误差、有限视野、16次派发间隔、未来到达以及保护覆盖均破坏这种推论。标准rollout的改进性质不能直接移植到本启发式。')
page('5｜实验设计与可复现协议',
'每次2000项请求、三个用户、四通道，主负载0.88。基础大小1/4/12按75%/20%/5%生成；保留随机耗时、2%额外慢请求、公开估计误差和原场景机制。',
'新增成批到达：将平稳请求到达时刻向下对齐到20单位间隔，再统一缩放以保持原批次最终到达时刻。它保留相同请求与平均输入负载，改变局部聚集形态。它是补充测试，不是现实数据。',
'开发种子300—303，主测试400—411，额外负载测试500—507。三组不重叠；算法参数在运行前写入protocol，没有根据测试结果选参。在线更新只使用每次运行内部已经完成的请求。',
'主试验：5场景×16种子×9方法=720次，其中开发180、独立测试540。负载扩展：2场景×2负载×8种子×5方法=160次，总880次。',
'相同场景、负载、种子下，各方法使用相同请求及哈希。六种原方法在新模拟适配器上逐请求对照原实现；另做6项功能测试和全部运行的并发/时间关系审计。',
'报告均值先逐次运行算指标再跨种子平均；改善率先按种子配对计算。区间为3000次种子自助重采样的描述区间，未做多重比较校正，不能将请求当作独立实验。')
for scenario in NAMES:
    page('6｜独立主测试：'+NAMES[scenario],f'条件：负载0.88，12个未参与开发的随机种子，每次2000项。下表包含全部9种方法，风险和等待越低越好；F接近1表示该组间代理较接近。')
    rows=[['方法','平均响应','CVaR95','最大等待','F']]
    for method in LABEL:
        m=get(scenario,method)['metrics'];rows.append([LABEL[method],f'{m["mean"]:.3f}',f'{m["cvar95"]:.3f}',f'{m["max_wait"]:.3f}',f'{m["tenant_slowdown_ratio"]:.3f}'])
    table(rows,[125,95,95,100,90])
    r=get(scenario);base=get(scenario,'fifo');v2=get(scenario,'v2')
    story.extend([p('V3相对FIFO的配对分析','h'),p(f'尾风险平均改善{r["paired_improvement_percent"]:+.3f}%，描述区间[{r["bootstrap95"][0]:+.3f}%, {r["bootstrap95"][1]:+.3f}%]，12个种子中胜出{r["wins"]}次。正数表示V3风险更低。'),p(f'V3保护接管{100*r["guard_fraction"]:.1f}%派发。V2风险均值{v2["metrics"]["cvar95"]:.3f}，V3为{r["metrics"]["cvar95"]:.3f}；改善初版与胜过FIFO是两种不同结论。'),p('平均响应可能降低而尾风险变差，应按主要目标评价。接近零的改善不能仅凭小数正负宣布优势；单场景也不能代表所有工作负载。')])
page('7｜组件消融：收益究竟来自哪里',
'完整V3、去校准版和去保护版使用同一组输入。去校准版仍接收完成事件，但决策预测固定使用公开估计；去保护版保留校准和推演，不用等待保护。')
table([['场景','V3风险','去校准风险','去保护风险','保护占比']]+[[NAMES[s],f'{get(s)["metrics"]["cvar95"]:.2f}',f'{get(s,"v3_no_calibration")["metrics"]["cvar95"]:.2f}',f'{get(s,"v3_no_guard")["metrics"]["cvar95"]:.2f}',f'{100*get(s)["guard_fraction"]:.1f}%'] for s in NAMES],[105,100,100,100,100])
story.extend([p('结果解释','h'),p('校准并没有在所有环境中改善风险，平稳与估计不准场景的去校准均值反而略低。这提示简单乘法系数不足以处理加性慢请求和个体误差；不能把“有学习”自动等同于“学习有效”。'),p('突发和用户变化下，完整V3有较高保护占比，去保护版风险略升。这支持继续分析保护的重要性，但没有严格证明它是所有改善的唯一来源。完整的二因素交互分析还需同时去掉两组件及更多独立样本。')])
page('8｜负载扩展：离开主实验条件',
'使用新种子500—507，将平均负载改为0.70与0.95，测试平稳和成批到达；所有规则参数保持冻结。这检验负载迁移，不代表对任意分布外数据的鲁棒性。')
rows=[['场景/负载','FIFO风险','V3风险','配对改善','描述区间 %']]
for s in ['stationary','batch']:
    for load in [.70,.95]:
        r=get(s,phase='ood',load=load);b=get(s,'fifo','ood',load)
        rows.append([NAMES[s]+'/'+str(load),f'{b["metrics"]["cvar95"]:.2f}',f'{r["metrics"]["cvar95"]:.2f}',f'{r["paired_improvement_percent"]:+.2f}%',f'{r["bootstrap95"][0]:+.2f} ~ {r["bootstrap95"][1]:+.2f}'])
table(rows,[115,90,90,90,120])
story.append(p('低负载下保护少触发，也没有稳定建立尾风险优势。成批低负载中可能有很小正均值，但区间包含零。本次不从多条件中挑出该点宣称方法成功。'))
page('9｜运行证据与计算成本',f'完整运行{EXEC["runs"]}次，实际耗时约{EXEC["elapsed_seconds"]:.1f}秒。该时间是本机记录，包含输出和分析，不是硬件吞吐基准；重复执行会随机器负载变化。')
table([['场景','FIFO单次秒','V2单次秒','V3单次秒','V3/FIFO']]+[[NAMES[s],f'{get(s,"fifo")["seconds"]:.4f}',f'{get(s,"v2")["seconds"]:.4f}',f'{get(s)["seconds"]:.4f}',f'{get(s)["seconds"]/get(s,"fifo")["seconds"]:.1f}'] for s in NAMES],[105,100,100,100,100])
trace=json.loads((ROOT/'results/traces/stationary_v3.json').read_text());events=trace['events']
story.extend([p('真实计划事件示例：平稳场景，种子400','h')])
for e in [events[0],events[len(events)//2],events[-1]]:
    story.append(p(f'派发计数{e["dispatch"]}，队列{e["queue"]}，推演{e["horizon"]}项，选择{e["selected"]}；三个用户系数为'+', '.join(f'{x:.3f}' for x in e['calibration'])+'。','small'))
story.append(p('初始系数为1，随后随完成反馈变化，证明模型确实在线更新。系数变化本身不是性能提升证据；需结合组件对照。完整分数和请求级时间可在轨迹JSON中查阅。'))
page('10｜受限特例：最短处理优先的数学边界',
'命题：单服务器、所有n项请求同时到达、实际服务时间已知且为正、非抢占且不主动空闲时，将任务按服务时间从小到大排列，会最小化任意置信水平alpha∈[0,1)下的经验CVaR响应。该性质是排序的基础结论，本报告独立推导，不主张首次发现。',
'证明：记从小到大的服务时间为s(1),…,s(n)。任意排列中第k项完成的时刻，是所选前k项服务时间之和，必不小于全部任务中最小k项之和。短任务优先恰好同时达到这n个前缀下界。',
'因此，将完成响应按从小到大排序后，每个坐标都不大于任意其他排列的对应坐标。经验上尾CVaR是这些坐标最大的若干项的非负加权平均，边界允许分数权重，故同样达到最小值。',
'核验：服务时间[1,4,12,2,8,3,7]有5040个排列。程序逐一验证前缀支配关系，并在alpha=0.5、0.75、0.95检查CVaR。短任务优先完成时刻为[1,3,6,10,17,25,37]，全部通过。',
'限制：异步到达时响应需要减去不同的到达时刻，多服务器不能用同一前缀论证，估计耗时也不是真实耗时。因此该命题不证明原随机队列应始终使用短任务优先。')
page('11｜形成的新研究问题与下一步方法',
'问题A：在有限推演视野和延迟观测下，如何量化预测误差对真实尾风险的影响？本次乘法均值校准仍可能低估极端慢任务，后续应比较分位数或区间预测，并保留预测置信信息。',
'问题B：如何使保护既限制等待，又保留规则选择空间？本次保护覆盖约一半派发的拥塞条件下，复杂规划接近FIFO。可以研究保护预算或基于预测剩余工作量的触发；必须重新用独立种子验证。',
'问题C：是否应把均值、尾风险、用户差异写成明确约束，而非任意加权和？当前0.15均值权重与F监测不保证公平，需要先研究可行域和不可实现的反例。',
'这三项是由实验提出的具体问题，不宣称首次提出公认开放问题。当前贡献是实现并验证一个候选方法、揭示其失败条件、连接受限数学特例与真实信息限制。尚未完成一般最优策略或硬约束证明。')
page('12｜结论、复现与参考文献',
'期末结论：新方法不是“更多轮V2”，而是加入在线服务模型和可解释的规则推演；扩展了测试维度、消融、日志和数学证明。但复杂度增加尚未换来相对FIFO的稳定尾风险收益，属于需要继续改进的候选方法。',
'复现：执行python reproduce.py可完整重跑并逐项比较；也可先执行python run_final.py，再用verify_final.py的--results-dir参数指定generated/final_study进行核验。默认新结果不覆盖已附results。完整主测试和额外负载表见aggregate.json，45个示例完整轨迹见results/traces。',
'重新生成报告：python build_final_report.py。PDF和图表需要ReportLab和中文TrueType字体，可用TAIL_CJK_FONT指定；核心调度、实验、数学核验只需要Python标准库。',
'参考1：Bertsekas等，Rollout Algorithms for Combinatorial Optimization。https://www.mit.edu/~dimitrib/rollout.pdf 。提供启发式推演的背景；其保证不自动适用于本项目的有限、有误差推演。',
'参考2：Bertsekas，Approximate Dynamic Programming and Model Predictive Control。https://www.mit.edu/~dimitrib/ADP-MPC.pdf 。提供动态规划与滚动规划的关系背景。',
'参考3：Rockafellar与Uryasev，Optimization of Conditional Value-at-Risk，2000，DOI:10.21314/JOR.2000.038。本文仅采用风险度量背景，不继承投资模型或其优化算法。',
'数据来源：本地合成生成器与真实程序输出。没有使用真实个人数据，没有上传GitHub；不主张解决原工程题或获得首次方法发现。')
def foot(c,d):
    c.setFont('CJK',8);c.setFillColor(colors.HexColor('#526676'));c.drawString(44,27,'多用户队列研究智能体  期末项目  2026-12-02');c.drawRightString(551,27,str(d.page))
SimpleDocTemplate(str(OUT/'期末研究报告.pdf'),pagesize=(595.28,841.89),leftMargin=44,rightMargin=44,topMargin=38,bottomMargin=47,title='延迟反馈下的多用户队列调度期末研究报告').build(story,onFirstPage=foot,onLaterPages=foot)
print(OUT/'期末研究报告.pdf')
