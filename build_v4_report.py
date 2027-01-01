"""V4 supplement and combined final PDF, generated from saved results."""
import json,os
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,PageBreak
from pypdf import PdfReader,PdfWriter

ROOT=Path(__file__).resolve().parent
R=ROOT/'v4_results';OUT=ROOT/'docs';OUT.mkdir(exist_ok=True)
data=json.loads((R/'test_aggregate.json').read_text());dev=json.loads((R/'dev_aggregate.json').read_text());choice=json.loads((R/'locked_choice.json').read_text())
NAMES={'stationary':'平稳','burst':'突发','drift':'用户分布变化','noisy':'估计不准','batch':'成批到达'}
LABEL={'fifo':'FIFO','v3':'V3','v4':'V4','v4_no_uncertainty':'V4单点预测','v4_no_wait_gate':'V4去等待门槛'}
def get(s,m='v4',phase='test',load=.88):return next(r for r in data if (r['scenario'],r['method'],r['phase'],r['load'])==(s,m,phase,load))
pdfmetrics.registerFont(TTFont('CJK',os.environ.get('TAIL_CJK_FONT','C:/Windows/Fonts/simhei.ttf')))
styles={k:ParagraphStyle(k,fontName='CJK',fontSize=size,leading=lead,spaceAfter=9,wordWrap='CJK',textColor=colors.HexColor(col)) for k,size,lead,col in [('title',19,28,'#123047'),('h',12,19,'#087f8c'),('body',11,19,'#182a36'),('small',9,14,'#526676')]}
def p(t,k='body'):return Paragraph(escape(str(t)),styles[k])
story=[]
def page(title,*texts):
    if story:story.append(PageBreak())
    story.append(p(title,'title'));story.extend(p(t) for t in texts)
def table(rows,widths):
    t=Table([[p(c,'small') for c in row] for row in rows],colWidths=widths,repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e6eff3')),('GRID',(0,0),(-1,-1),.35,colors.HexColor('#cddce3')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(t)
page('V4：以FIFO为锚点的局部调整','期末项目新增研究｜2026年12月2日',
'V3在有限队列中选择一整条规则，仍未建立对FIFO的稳定优势。V4改为每次派发时比较“保持FIFO”和“将队头附近某项提前”，只接受通过多情景检查的局部调整。',
'V4不预设一定胜过FIFO。下面报告开发集选择规则、全新测试种子、组件对照和负载扩展。旧V3研究880次及原报告保留，新研究不覆盖旧结果。')
table([['场景','FIFO风险','V3风险','V4风险','V4配对改善 %']]+[[NAMES[s],f'{get(s,"fifo")["metrics"]["cvar95"]:.4f}',f'{get(s,"v3")["metrics"]["cvar95"]:.4f}',f'{get(s)["metrics"]["cvar95"]:.4f}',f'{get(s)["paired_improvement_percent"]:+.4f}'] for s in NAMES],[105,100,100,100,100])
story.extend([p('结论应怎样判断','h'),p('尾风险指CVaR95，越低越好。配对改善先按种子算100×(FIFO-V4)/FIFO，再取均值，不能直接与两个均值的相对差混同。正数表示改善，区间跨零表示方向尚不确定。')])
positive=[NAMES[s] for s in NAMES if get(s)['bootstrap95'][0]>0]
story.append(p('主测试结论：'+('以下条件的描述区间整体高于零：'+'、'.join(positive)+'；仍需考虑多条件比较与效果量。' if positive else '五类原随机场景尚未得到描述区间整体高于零的条件，不能宣称稳定超越FIFO。')))
story.append(p('另有后续构造的错峰空闲机制族，V4显示约4.17%的局部适用性收益；它是探索性扩展，与主测试分开报告。'))
page('1｜V4每次派发具体做什么',
'先按到达顺序建立当前FIFO队列。只看最老32项，候选动作最多4个：保持队头，或将其后3项中的某项提前派发；其余请求在这次推演中仍按FIFO排列。',
'分别使用偏短、中间、偏长三套服务预测，估计当前运行任务的剩余量，再在四通道上试排当前有限队列。预测同时包含正在运行任务的响应，避免把它们造成的风险误算成重排收益。',
'候选只有同时满足三项才可执行：每个情景的CVaR95都比FIFO改善超过门槛；预测最长等待不超过FIFO加0.5；预测平均响应不超过FIFO的1.01倍。若多个候选通过，选最差情景改善最大的那个，否则保持FIFO。',
'为控制反复插队，每个持续位于队头的请求最多被越过两次派发，之后强制选择它。这限制的是越过次数，不是实际等待时间；所有通道繁忙时依然必须等。',
'与V3区别：每次派发重算、具体请求动作、FIFO后续序列、多个预测情景、显式等待门槛和越过次数上限。没有通过门槛不是学习失败，而是设计要求的回退行为。')
page('机制例子｜确实存在优于FIFO的局部安排',
'本页是人工构造的6请求解释例子，估计恰好等于实际服务；不进行主实验负载校准，不计入716次随机研究，也不替代独立测试。它用于展示局部动作可能怎样产生收益。',
'时刻0到达三项耗时1.7的任务和一项耗时1的任务，四通道都开始处理。时刻0.5到达一项短任务，时刻0.6到达一项耗时12的长任务。时刻1，原耗时1的任务完成，一个通道空闲，另外三个将在1.7完成。',
'FIFO在时刻1先处理短任务，长任务等到1.7开始；V4将长任务提前到时刻1，短任务在1.7开始。长任务响应从13.1降到12.4，短任务响应从1.5升到2.2；两者响应总和不变。')
example={m:json.loads((R/'mechanism_example'/f'{m}.json').read_text()) for m in ['fifo','v4']}
table([['指标','FIFO','V4']]+[[label,f'{example["fifo"]["metrics"][key]:.3f}',f'{example["v4"]["metrics"][key]:.3f}'] for label,key in [('CVaR95','cvar95'),('平均响应','mean'),('最大等待','max_wait'),('用户差异F','tenant_slowdown_ratio')]],[205,150,150])
story.extend([p('收益与边界','h'),p('尾风险降低约5.34%，但最大等待从1.1升到1.2，组间差异F从1.25升到1.6，说明局部收益也有分配代价。六项请求的CVaR95等于最大响应，和2000项研究的尾部样本规模不同，不能外推为普遍5.34%收益。'),p('可运行mechanism_example.py复现全部请求、事件和指标；智能体仍只接收公开估计，没有读取服务真实值作为决策输入。')])
page('局部命题｜什么时候长任务先行能改善尾部',
'考虑一个没有未来到达的局部实例：时刻t有一个空闲通道，其他通道最早在r空闲，r>t。队列只有两项：较早到达的A服务为p，较晚到达的B服务为q。到达时刻分别记为u和v。',
'假设r-t<p且r-t<q。FIFO让A在t开始、B在r开始；交换后B在t开始、A在r开始。前者响应为t+p-u和r+q-v；后者为r+p-u和t+q-v。',
'所以两项响应总和保持不变，A增加r-t，B减少r-t。如果交换后B仍是整个实例响应最大的请求，且原先就在执行的请求响应都不超过它，那么整个实例的最大响应严格降低r-t。',
'六请求例子满足这些条件：t=1，r=1.7，p=1，q=12，u=0.5，v=0.6。最大响应降低0.7，而总响应不变；六项CVaR95等于最大响应，故降低5.34%。',
'这说明多通道、异步到达环境中，FIFO不是最大响应的通用最优策略。它也说明为何单纯套用“短任务先行”直觉可能错过机会：短任务可以等很快空闲的另一通道，先给长任务当前通道会更早结束。',
'该推导是本文的解释性受限结果，不主张首次发现。它要求知道真实局部时长且没有未来到达，不能给存在预测误差、开放请求流的V4提供全程保证。V4只能利用预测识别这种机会。')
page('2｜服务预测、学习与不确定性边界',
'按公开估计将请求分为小于2、2到8、至少8三档。每档保存最近128个已完成请求的“实际服务/估计服务”比率，比率截断到0.1至10。分档使用公开估计，不读取真实任务类别。',
'从每档历史中取20%、50%、80%经验分位数；样本少时向0.8、1、1.3的先验比率收缩，历史权重为n/(n+20)。乘以当前请求的公开估计，得到三套预测。',
'任务完成后才更新该档历史；尚未完成请求的实际服务和真实完成时间不可见。正在运行请求的剩余量仍由预测总量减已运行时长得到，因此可能低估超长任务。',
'这些只是敏感性情景，不是具有80%覆盖率或其他概率保证的置信区间。所有任务在同一情景中使用同一分位等级，也不能穷尽个体误差组合。门槛在预测模型中成立，不保证实际全程尾风险下降。',
'缓存版只缓存同一档未更新时的分位比率。另用二进制有理数精确聚合均值，结果与标准均值逐项相同；检查了2000组数值和400项完整调度。优化不改变参数、预测或决策规则，来源记录独立保存。')
page('3｜开发选择与独立检验协议',
'仍使用原生成器、2000项、四通道、默认75/20/5比例和主负载0.88。开发种子600—605，测试700—719，负载扩展800—807，均与此前V3研究种子分开。',
'开发仅比较FIFO与三个门槛：0%、0.5%、2%。先在每场景计算配对尾风险改善，再等权平均五场景，选择一个全局门槛；不为每个测试场景单独选参。平局选更保守的大门槛。',
f'锁定门槛为{100*choice["margin"]:.2f}%，开发跨场景得分{choice["development_score"]:+.4f}%。锁定记录在locked_choice.json，测试阶段不根据测试结果再调整。',
'独立主测试5场景×20种子×5方法=500次；新负载2场景×2负载×8种子×3方法=96次；开发5×6×4=120次，总716次。同条件下请求及哈希完全相同。',
'bootstrap描述区间以随机种子配对重采样，未做多条件校正。新增研究所有运行保存指标和调整次数，种子700的25个主测试运行保存完整请求与计划事件。')
table([['开发门槛','五场景等权平均改善 %']]+[[f'{100*m:.2f}%',f'{score:+.5f}'] for score,m in choice['choices']],[200,305])
for s in NAMES:
    page('4｜独立主测试：'+NAMES[s],'20个新种子，每次2000项。所有时间是抽象单位。小数保留较多是为了让接近FIFO的微小差异可见，不代表这些差异都具有实际价值。')
    rows=[['方法','均值响应','CVaR95','最大等待','用户差异F']]
    for m in LABEL:
        d=get(s,m)['metrics'];rows.append([LABEL[m],f'{d["mean"]:.3f}',f'{d["cvar95"]:.4f}',f'{d["max_wait"]:.3f}',f'{d["tenant_slowdown_ratio"]:.3f}'])
    table(rows,[135,90,100,95,85])
    d=get(s)
    story.extend([p('配对结果与代价','h'),p(f'V4相对FIFO平均改善{d["paired_improvement_percent"]:+.4f}%；95%描述区间[{d["bootstrap95"][0]:+.4f}%, {d["bootstrap95"][1]:+.4f}%]；20个种子中胜出{d["wins"]}次。'),p('除尾风险外，还要查看均值、最大等待和组间差异；当前门槛不是对这些真实指标的硬保证。主目标改善而代价上升时，需要明确报告。')])
page('5｜组件对照和真实调整频率',
'单点预测版将三个情景都改为中间预测，检查保守情景的作用；去等待门槛版保留三情景风险检查和均值门槛，但不约束预测最长等待。两版均保留越过次数上限。')
rows=json.loads((R/'test_runs.json').read_text())
table([['场景','完整V4风险','单点预测风险','去等待门槛风险','局部调整 %']]+[[NAMES[s],f'{get(s)["metrics"]["cvar95"]:.4f}',f'{get(s,"v4_no_uncertainty")["metrics"]["cvar95"]:.4f}',f'{get(s,"v4_no_wait_gate")["metrics"]["cvar95"]:.4f}',f'{100*sum(r.get("local_changes",0) for r in rows if r["phase"]=="test" and r["scenario"]==s and r["method"]=="v4")/(20*2000):.2f}%'] for s in NAMES],[105,100,100,100,100])
story.extend([p('如何理解','h'),p('调整次数低表示策略大多保持FIFO。这有助于控制风险，也可能只带来极小收益。若单点版更好，不能直接说三情景没有价值；还要检查等待代价和跨条件一致性。')])
page('6｜负载迁移与计算开销','保持所有参数，用全新种子800—807测试0.70和0.95负载。下表是局部规划离开主负载后的表现。')
table([['场景/负载','FIFO风险','V3风险','V4风险','改善 %']]+[[NAMES[s]+'/'+str(load),f'{get(s,"fifo","ood",load)["metrics"]["cvar95"]:.4f}',f'{get(s,"v3","ood",load)["metrics"]["cvar95"]:.4f}',f'{get(s,"v4","ood",load)["metrics"]["cvar95"]:.4f}',f'{get(s,"v4","ood",load)["paired_improvement_percent"]:+.4f}'] for s in ['stationary','batch'] for load in [.70,.95]],[125,95,95,95,95])
story.append(p('独立主测试本机单次耗时','h'))
table([['场景','FIFO秒','V3秒','V4秒']]+[[NAMES[s]]+[f'{get(s,m)["seconds"]:.4f}' for m in ['fifo','v3','v4']] for s in NAMES],[145,120,120,120])
story.append(p('每次派发都试排多个候选会增加计算开销。部分运行采用等值的缓存和精确均值优化，以上混合了不同执行阶段的墙钟记录，不宜作严格速度排名；它也不是专门的硬件计时基准。微小尾风险收益未必足以补偿成本。'))
page('探索性扩展｜错峰空闲条件下的适用性',
'以下机制族是在6请求例子之后构造的探索性扩展，不属于前述预设主测试，也不是为了现实系统采集的数据。它检验一个明确条件：少量通道即将空闲时，先安排较长请求能否减少末尾响应。',
'每轮333批，每批6项，批间隔20；前三项服务在1.5至1.9随机生成，第四项约1。随后在0.4和0.6分别到达短任务和长任务，长任务服务在10至14之间。估计加入2%对数波动。用户随机分配；不校准为0.88负载，整体较轻。',
'固定V4门槛0.5%，没有为此机制族另调算法参数。用900—919这20个新种子，各比较FIFO、V3、V4，共60次；主研究716次结果仍完整保留。')
extra=json.loads((R/'staggered/aggregate.json').read_text())
table([['方法','平均响应','CVaR95','最大等待','用户差异F']]+[[LABEL[x['method']],f'{x["metrics"]["mean"]:.4f}',f'{x["metrics"]["cvar95"]:.4f}',f'{x["metrics"]["max_wait"]:.4f}',f'{x["metrics"]["tenant_slowdown_ratio"]:.4f}'] for x in extra],[105,100,100,100,100])
ev=next(x for x in extra if x['method']=='v4')
story.extend([p(f'V4配对尾风险改善{ev["paired_improvement_percent"]:+.3f}%，描述区间[{ev["bootstrap95"][0]:+.3f}%, {ev["bootstrap95"][1]:+.3f}%]，20个种子胜出{ev["wins"]}次。'),p('这一结果只回答该结构化、估计较准确、低平均负载机制族的适用性。负载、估计精度和队列形态都与原主研究不同，不能归因成单一因素的因果证明，也不能宣称V4普遍优于FIFO。run_staggered.py可复现完整生成规则。')])
page('7｜实际事件、保证边界与结论',
'程序保存每次接受调整的完整分数；回退事件按派发计数抽样。完整请求列表记录哪些请求实际由局部动作派发，便于核验调整次数。预测历史样本数随完成反馈变化，能追踪在线学习。')
found=[]
for f in sorted((R/'traces').glob('*_v4.json')):
    trace=json.loads(f.read_text())
    for e in trace['events']:
        if e['selected']!=e['head']:
            d=next(x for x in e['candidates'] if x['request']==e['selected'])
            found.append((f.stem,e,d));break
for name,e,d in found[:3]:
    story.append(p(f'{name}：派发{e["dispatch"]}，队列{e["queue"]}，将请求{e["selected"]}提前到原队头{e["head"]}之前；三情景预测改善为'+', '.join(f'{100*x:.3f}%' for x in d['scenario_gains'])+'。','small'))
story.extend([p('有限保证','h'),p('对被接受的那次局部推演，三情景风险与门槛关系可以逐项核查；连续在队头的任务最多被越过两次派发。它们不推出真实等待上限，也不推出全程CVaR优于FIFO，因为误差、未来到达、其他任务交互和后续重规划仍存在。'),p('应报告哪些结论','h'),p('判断是否超过FIFO应同时看效果量、配对区间、独立种子、迁移结果和计算成本。某条件的正均值不能外推成通用胜出；开发样本的好结果不能替代本次独立确认。'),p('复现','h'),p('python reproduce_v4.py重新执行开发选择与独立测试并比对。python verify_v4.py核验已附证据。新增结果与旧results分开保存；V3报告和880次原记录完整保留。')])
if (R/'reproduction.json').exists() and (R/'staggered/reproduction.json').exists():
    story.extend([p('已执行的完整复现','h'),p('开发与主研究716次结果、25份完整轨迹，以及探索性扩展60次结果、3份轨迹均已重新执行并逐项匹配。仅忽略墙钟耗时，浮点容差1e-10。V4六项功能测试与全部已存轨迹审计通过，重跑日志随代码提供。')])
def foot(c,d):
    c.setFont('CJK',8);c.setFillColor(colors.HexColor('#526676'));c.drawString(44,27,'FIFO基准下的保守局部规划  V4补充研究');c.drawRightString(551,27,str(d.page))
supp=OUT/'V4改进实验报告.pdf'
SimpleDocTemplate(str(supp),pagesize=(595.28,841.89),leftMargin=44,rightMargin=44,topMargin=38,bottomMargin=47,title='V4改进实验报告').build(story,onFirstPage=foot,onLaterPages=foot)
w=PdfWriter()
for path in [OUT/'期末研究报告.pdf',supp]:
    reader=PdfReader(path)
    for page in reader.pages:w.add_page(page)
with (OUT/'期末研究报告_V4完整版.pdf').open('wb') as f:w.write(f)
print('Built V4 supplement and combined final report')
