from pathlib import Path
import json
from math import hypot

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "01-plan" / "plan-76-3d-revised.oas.json"
OUTPUT = HERE / "Квартира 76 - план электрики.pdf"
M = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
W, H = landscape(A3)
FONT = Path(r"C:\Windows\Fonts")
pdfmetrics.registerFont(TTFont("Plan", str(FONT / "arial.ttf")))
pdfmetrics.registerFont(TTFont("PlanBold", str(FONT / "arialbd.ttf")))
C = canvas.Canvas(str(OUTPUT), pagesize=(W, H), pageCompression=1)
C.setTitle("Квартира 76 - план электрики и проводки")
C.setSubject("Эскиз по согласуемой расстановке мебели")

INK = "#233630"
MUTE = "#526760"
GRID = "#d8e1db"
TEAL = "#137063"
BLUE = "#23639c"
RED = "#9c4430"
PLUM = "#795281"
OCHRE = "#916612"
PAPER = "#f7f8f5"
S = 0.091
X0, Y0 = 153, 624
PX = 799


def at(point):
    x, z = point
    return X0 + S*x, Y0 - S*z


def text(x, y, value, size=11, color=INK, bold=False, anchor="left"):
    C.setFont("PlanBold" if bold else "Plan", size)
    C.setFillColor(HexColor(color))
    draw = {"left": C.drawString, "right": C.drawRightString, "center": C.drawCentredString}
    draw[anchor](x, y, value)


def wrapped(x, y, value, width, size=10, leading=14, color=MUTE):
    row = ""
    for word in value.split():
        proposed = (row + " " + word).strip()
        if row and pdfmetrics.stringWidth(proposed, "Plan", size) > width:
            text(x, y, row, size, color)
            row, y = word, y-leading
        else:
            row = proposed
    if row:
        text(x, y, row, size, color)
    return y-leading


def line(a, b, color=INK, width=1, dash=None):
    C.setStrokeColor(HexColor(color))
    C.setLineWidth(width)
    C.setDash(dash or [])
    C.line(*a, *b)
    C.setDash([])


def path(points, color, width=1, dash=None):
    for a, b in zip(points, points[1:]):
        line(at(a), at(b), color, width, dash)


def rect(x, y, w, h, fill, stroke=None):
    C.setFillColor(HexColor(fill))
    C.setStrokeColor(HexColor(stroke or fill))
    C.setLineWidth(.55)
    C.rect(x, y, w, h, fill=1, stroke=bool(stroke))


def sheet(number, title, subtitle):
    rect(0, 0, W, H, "#ffffff")
    rect(0, H-14, W, 14, TEAL)
    text(40, H-44, "ЖК «ДРУЖБА»  /  КВАРТИРА 76  /  ЭЛЕКТРИКА", 11, TEAL, True)
    text(40, H-94, title, 30, INK, True)
    text(40, H-119, subtitle, 11, MUTE)
    line((40, H-137), (W-40, H-137), GRID)
    line((778, 153), (778, H-150), GRID)
    line((40, 65), (W-40, 65), GRID)
    text(40, 44, "Эскиз для согласования с электромонтажником. Размеры и высоты в мм от чистовых поверхностей.", 9, MUTE)
    text(40, 29, "Источник геометрии: план застройщика и расстановка квартиры № 76, версия plan-76-3d-revised.", 8.5, MUTE)
    text(W-40, 37, number, 11, TEAL, True, "right")


def box_bounds(polygon):
    xs = [p["x"] for p in polygon["points"]]
    zs = [-p["y"] for p in polygon["points"]]
    return min(xs), min(zs), max(xs), max(zs)


def block(polygon, color, stroke=None):
    x1, z1, x2, z2 = box_bounds(polygon)
    x, y = at((x1, z2))
    rect(x, y, (x2-x1)*S, (z2-z1)*S, color, stroke)


def dimension(a, b, label):
    p, q = at(a), at(b)
    line(p, q, MUTE, .6)
    for x, y in [p, q]:
        line((x-2, y-4), (x+2, y+4), MUTE, .6)
    if a[0] == b[0]:
        C.saveState()
        C.translate(p[0]-6, (p[1]+q[1])/2)
        C.rotate(90)
        text(0, 0, label, 9, MUTE, True, "center")
        C.restoreState()
    else:
        text((p[0]+q[0])/2, p[1]+6, label, 9, MUTE, True, "center")


def base():
    for room in M["rooms"]:
        block(room["boundary_polygon"], {"bath":"#eef3f3", "loggia":"#f0f3ec"}.get(room["id"], PAPER))
    for item in M["furniture"]:
        block(item["footprint"], "#e3e7e0", "#c0c9c0")
    for wall in M["walls"]:
        p = (wall["from"]["x"], -wall["from"]["y"])
        q = (wall["to"]["x"], -wall["to"]["y"])
        length = hypot(q[0]-p[0], q[1]-p[1])
        def along(distance):
            fraction = distance/length
            return (p[0]+(q[0]-p[0])*fraction, p[1]+(q[1]-p[1])*fraction)
        start = 0
        openings = sorted((o for o in M["openings"] if o["in_wall"] == wall["id"]),
                          key=lambda o:o["position_along_wall_mm"])
        for o in openings:
            lo = o["position_along_wall_mm"]
            hi = lo + o["width_mm"]
            path([along(start),along(lo)], INK, 2.5)
            if o["opening_type"] == "window":
                path([along(lo),along(hi)], "#639aab", 2)
            start = hi
        path([along(start),q], INK, 2.5)
    for door in M["metadata"]["door_leaves"]:
        path(door, "#879a90", .75, [3,2])
    for point, name in [((-520,1930),"ЛОДЖИЯ"),((1150,750),"КОМНАТА"),
                        ((3520,1870),"КУХНЯ"),((5310,865),"САНУЗЕЛ"),((5550,2995),"ПРИХОЖАЯ")]:
        text(*at(point), name, 7.5, "#67786d", True, "center")
    for a,b,label in [(0,3035,"3035"),(3035,4385,"1350"),(4385,6275,"1890")]:
        dimension((a,-440),(b,-440),label)
    dimension((-1240,0),(-1240,3775),"3775")
    dimension((0,4055),(1000,4055),"1 м")
    text(*at((6270,4070)), "Оси X/Z на плане: X вправо, Z вниз; начало в верхнем левом углу комнаты.", 7.7, MUTE, anchor="right")


def mark(point, code, kind, label=None):
    x,y = at(point)
    color = {"socket":TEAL, "fixed":RED, "data":BLUE, "switch":PLUM,
             "lamp":OCHRE, "board":INK, "junction":INK}[kind]
    C.setStrokeColor(HexColor(color))
    C.setFillColor(white)
    C.setLineWidth(1.1)
    if kind in ("fixed", "board"):
        radius = 4 if kind == "fixed" else 5
        C.rect(x-radius,y-radius,2*radius,2*radius,fill=1,stroke=1)
    elif kind in ("switch", "data"):
        symbol = C.beginPath()
        symbol.moveTo(x,y+5)
        symbol.lineTo(x+5,y)
        symbol.lineTo(x,y-5)
        symbol.lineTo(x-5,y)
        symbol.close()
        C.drawPath(symbol,fill=1,stroke=1)
    else:
        radius=3 if kind=="junction" else 4.4
        C.circle(x,y,radius,stroke=1,fill=1)
        if kind=="lamp":
            line((x-2.5,y-2.5),(x+2.5,y+2.5),color,.7)
            line((x-2.5,y+2.5),(x+2.5,y-2.5),color,.7)
    lx,ly = at(label) if label else (x+8,y+5)
    if label:
        line((x,y),(lx-2,ly+2),color,.55)
    C.setFillColor(white)
    box_width=pdfmetrics.stringWidth(code,"PlanBold",8)+4
    C.rect(lx-2,ly-2,box_width,10,fill=1,stroke=0)
    text(lx,ly,code,8,color,True)


Q = (5570,2240)
# Codes, groups, projected X/Z locations, height above finished floor, and installation notes.
POWER = [
    ("Р1","G01",(530,3715),300,"2×230 В у левого торца дивана","socket",None),
    ("Р2","G01",(2760,3720),650,"2×230 В над приставным столиком","socket",None),
    ("Р3","G01",(1170,50),300,"3×230 В за ТВ-тумбой, доступ через тумбу","socket",None),
    ("Р4","G01",(2770,55),300,"2×230 В у обеденного стола","socket",None),
    ("Р5","G01",(6020,2225),300,"1×230 В в прихожей, проверить створку двери","socket",(5920,2525)),
    ("К1","G02",(4340,685),1100,"2×230 В над зоной подготовки","socket",(3570,650)),
    ("К2","G02",(4340,1870),1100,"2×230 В над крайней тумбой с ящиками","socket",(3530,1620)),
    ("К3","G03",(4165,3715),2050,"Холодильник: доступная точка над пеналом","fixed",(4090,3525)),
    ("К4","G04",(4335,520),450,"ПММ: доступ через соседнюю сервисную секцию","fixed",(4460,410)),
    ("К5","G05",(4345,1825),350,"Духовка: в соседней доступной секции","fixed",(4550,1900)),
    ("К6","G06",(4335,1510),400,"Варочная: вывод по схеме выбранной панели","fixed",(3580,1330)),
    ("К7","G02",(4325,1180),2100,"Вытяжка: скрытая розетка верхнего шкафа","socket",(4470,980)),
    ("К8","G02",(4330,1680),1500,"СВЧ: доступная розетка в верхней нише","socket",(4485,1610)),
    ("Б1","G07",(4530,1760),1100,"Стиральная: у входа со стороны стиралки","fixed",(4690,1740)),
    ("Б2","G08",(6060,2020),1100,"Резервная розетка санузла у двери","socket",(6070,1870)),
    ("Р6","G11",(3330,55),2300,"Резерв кондиционера, точку подтвердить","fixed",None),
    ("Р7","G09",(205,50),2420,"Резерв привода шторы, если предусмотрен","fixed",None),
]
DATA = [
    ("С1",(1525,50),300,"2×RJ‑45 за ТВ-тумбой"),
    ("С2",(5710,2240),2000,"Ввод провайдера и место роутера"),
    ("С3",(6160,2215),1400,"Домофон / вызов, увязать с системой дома"),
]


def table_row(y, cols, size=8.8):
    for x,value,bold,color in cols:
        text(x,y,value,size,color,bold)
    line((PX,y-7),(W-40,y-7),GRID,.45)


def notes(x,y,title,paragraphs,width=720):
    text(x,y,title,11,INK,True)
    y-=19
    for p in paragraphs:
        y=wrapped(x,y,p,width,9.5,14)-6


sheet("ЭОМ-01 / 04","Розетки, выводы и слаботочные точки",
      "Привязки к расстановке мебели. H — предложенная высота центра точки от чистого пола.")
base()
mark(Q,"Щ?", "board",(5390,2415))
for code,group,point,h,description,kind,l in POWER:
    mark(point,code,kind,l)
for code,point,h,description in DATA:
    mark(point,code,"data",(point[0]+90,point[1]-210) if code!="С3" else (6175,2050))
text(PX,670,"Ведомость точек",15,INK,True)
for x,v in [(PX,"Код"),(834,"Гр."),(875,"H"),(911,"Назначение")]:
    text(x,649,v,9,MUTE,True)
for i,(code,group,point,h,description,kind,l) in enumerate(POWER):
    table_row(629-22*i,[(PX,code,True,TEAL),(834,group,False,MUTE),
                     (875,str(h),False,INK),(911,description,False,INK)])
for i,(code,point,h,description) in enumerate(DATA):
    table_row(247-22*i,[(PX,code,True,BLUE),(834,"СКС",False,MUTE),
                     (875,str(h),False,INK),(911,description,False,INK)])
table_row(181,[(PX,"Щ?",True,INK),(875,"1450",False,INK),(911,"Щит: место и высота для согласования",False,INK)])
notes(40,212,"Обозначения и привязки",
      ["Круг — розетка. Квадрат — силовой вывод или отдельная точка техники; способ подключения выбрать по паспорту. Ромб — слаботочная точка.",
       "Б1 и Б2 на плане предварительные. Подтвердить границы зон ванны по фактической сантехнике и допустимость точки. Б2 исключить, если подходящего места нет.",
       "К3–К8 размещать с доступом после монтажа кухни. Привязки уточнить по развёрткам и размерам выбранной техники. Щ? привязать к существующему вводу и проверить свободное открывание дверей."])
C.showPage()

LIGHTS = [
    ("Л1",[(1750,1950)],"G09","Общий потолочный свет комнаты"),
    ("Л2",[(2630,725)],"G09","Подвес над столом, по центру столешницы"),
    ("Л3",[(3520,535),(3520,1180),(3520,1810)],"G09","Потолочный свет вдоль кухни, 3 точки"),
    ("Л4",[(4215,550),(4215,2040)],"G09","Подсветка столешницы под шкафами"),
    ("Л5",[(5200,2680),(6000,2850)],"G09","Потолочный свет прихожей, 2 точки"),
    ("Л6",[(5225,1500)],"G10","Основной свет санузла"),
    ("Л7",[(6225,1050)],"G10","Вывод зеркала, H 1950 ориентировочно"),
    ("Л8",[(-530,1480)],"G09","Опция: светильник лоджии для её условий"),
    ("Л9",[(6225,355)],"G10","Резерв вентилятора, точка по вентканалу"),
]
SWITCH = [
    ("В1",(6100,2230),"Л5 и Л1","Прихожая, общий свет и проходное управление комнатой"),
    ("В2",(579,3715),"Л1","У дивана, вторая точка проходного управления"),
    ("В3",(4325,2070),"Л3 и Л4","Торец кухни, две клавиши"),
    ("В4",(5350,2230),"Л6, Л7 и Л9","Снаружи санузла; Л9 только после согласования"),
    ("В5",(160,2270),"Л8","В комнате у лоджии; предусмотреть при монтаже Л8"),
    ("В6",(2180,55),"Л2","У обеденной зоны, отдельная клавиша"),
]
LINKS = [
    (0,[(5850,2370),(3450,2370),(3450,2160),(1750,2160),(1750,1950)]),
    (1,[(579,2460),(1750,2460),(1750,1950)]),
    (0,[(5850,2370),(5850,2630),(5200,2630),(5200,2680)]),
    (0,[(5850,2370),(5850,2850),(6000,2850)]),
    (2,[(3350,2070),(3350,535),(3520,535)]),
    (2,[(3350,2070),(3350,1180),(3520,1180)]),
    (2,[(3350,2070),(3350,1810),(3520,1810)]),
    (2,[(4080,2070),(4080,550),(4215,550)]),
    (2,[(4080,2070),(4080,2040),(4215,2040)]),
    (3,[(5350,1500),(5225,1500)]),
    (3,[(5480,2230),(5480,1060),(6225,1060)]),
    (3,[(5480,2230),(5480,365),(6225,365)]),
    (4,[(350,2270),(350,1480),(-530,1480)]),
    (5,[(2180,725),(2630,725)]),
]
sheet("ЭОМ-02 / 04","Освещение и управление",
      "Пунктир показывает, какой выключатель управляет светом. Физические трассы см. на ЭОМ-03.")
base()
for i,ends in LINKS:
    path([SWITCH[i][1],*ends], "#a987b3", .84, [3,2])
for code,points,group,desc in LIGHTS:
    for no,point in enumerate(points,1):
        mark(point,code if len(points)==1 else f"{code}.{no}","lamp")
for code,point,targets,desc in SWITCH:
    mark(point,code,"switch")
text(PX,670,"Светильники и выводы",15,INK,True)
for i,(code,points,group,desc) in enumerate(LIGHTS):
    table_row(645-i*23,[(PX,code,True,OCHRE),(839,group,True,MUTE),(887,desc,False,INK)])
text(PX,417,"Выключатели",15,INK,True)
for i,(code,point,targets,desc) in enumerate(SWITCH):
    y=391-i*37
    text(PX,y,code,9,PLUM,True)
    text(835,y,targets,9,INK,True)
    wrapped(835,y-13,desc,W-878,8.5,10)
    line((PX,y-26),(W-40,y-26),GRID,.45)
notes(40,210,"Монтажные ориентиры",
      ["Выключатели: H 900, со стороны подхода к двери. В1 и В2 управляют Л1 из двух мест. Привязку клавиш, дверные наличники и место подвеса над столом уточнить на месте.",
       "У зеркала и под кухонными шкафами оставить доступ к драйверам. Тип светильников, вентилятора и способ подключения в санузле определить после проверки зон.",
       "Для Л8 проверить состояние лоджии и предусмотреть исполнение для её влажности и температуры. Фактическую высоту потолка и положение вентканала подтвердить обмером."])
C.showPage()

TRUNKS = [
    ("Ж",(5570,2360),TEAL,[(4700,2360),(3300,2360),(3300,3460),(530,3460),(530,3715)]),
    ("Ж",(3300,2360),TEAL,[(3300,120),(1170,120),(1170,50)]),
    ("К",(5570,2480),RED,[(4620,2480),(4100,2480),(4100,190),(4335,190)]),
    ("К",(4100,2480),RED,[(4100,3070),(4165,3070),(4165,3715)]),
    ("В",(5570,2300),BLUE,[(5570,1980),(4730,1980),(4530,1980),(4530,1760)]),
    ("В",(5570,1980),BLUE,[(6060,1980),(6060,2020)]),
    ("О",(5570,2580),OCHRE,[(3400,2580),(3400,1540),(1900,1540),(1900,830),(220,830),(220,1480),(-530,1480)]),
    ("О",(3400,1540),OCHRE,[(3400,530),(3520,530)]),
    ("О",(5570,2580),OCHRE,[(5500,2580),(5500,1370),(5225,1370),(5225,1500)]),
    ("С",(5710,2315),PLUM,[(4680,2315),(3550,2315),(3550,270),(1525,270),(1525,50)]),
]
BRANCHES = [
    (TEAL,[(2760,3460),(2760,3720)]),(TEAL,[(2770,120),(2770,55)]),
    (TEAL,[(5570,2360),(6020,2360),(6020,2225)]),(TEAL,[(3300,120),(3330,120),(3330,55)]),
    (RED,[(4100,520),(4335,520)]),(RED,[(4100,685),(4340,685)]),
    (RED,[(4100,1180),(4325,1180)]),(RED,[(4100,1510),(4335,1510)]),
    (RED,[(4100,1680),(4330,1680)]),(RED,[(4100,1825),(4345,1825)]),
    (RED,[(4100,1870),(4340,1870)]),
    (OCHRE,[(220,830),(220,50),(205,50)]),(OCHRE,[(1900,830),(2630,830),(2630,725)]),
    (OCHRE,[(1900,1540),(1750,1540),(1750,1950)]),
    (OCHRE,[(3520,530),(3520,1810)]),(OCHRE,[(3520,550),(4215,550),(4215,2040)]),
    (OCHRE,[(5500,2580),(5500,2680),(5200,2680)]),
    (OCHRE,[(5570,2580),(6000,2580),(6000,2850)]),
    (OCHRE,[(5500,1370),(5500,355),(6225,355)]),
    (OCHRE,[(5500,1050),(6225,1050)]),(OCHRE,[(220,1480),(160,1480),(160,2270)]),
    (OCHRE,[(6000,2580),(6100,2580),(6100,2230)]),
    (OCHRE,[(1900,1540),(1900,2320),(579,2320),(579,3715)]),
    (OCHRE,[(4215,2040),(4325,2040),(4325,2070)]),
    (OCHRE,[(5500,2230),(5350,2230)]),
    (OCHRE,[(1900,830),(2180,830),(2180,55)]),
    (PLUM,[(5710,2315),(6160,2315),(6160,2215)]),
]
GROUPS = [
    ("G01",TEAL,"Розетки комнаты и прихожей","Р1–Р5"),
    ("G02",RED,"Розетки рабочей зоны кухни, вытяжка и СВЧ","К1, К2, К7, К8"),
    ("G03",RED,"Холодильник","К3"),
    ("G04",RED,"Посудомоечная машина","К4"),
    ("G05",RED,"Духовка","К5"),
    ("G06",RED,"Варочная панель, отдельная линия","К6"),
    ("G07",BLUE,"Стиральная машина, отдельная линия","Б1"),
    ("G08",BLUE,"Резервная розетка санузла","Б2"),
    ("G09",OCHRE,"Свет сухих зон, лоджия и резерв шторы","Л1–Л5, Л8, Р7"),
    ("G10",OCHRE,"Свет, зеркало и резерв вентилятора санузла","Л6, Л7, Л9"),
    ("G11",TEAL,"Резерв кондиционера","Р6"),
    ("СКС",PLUM,"Интернет, домофон / вызов, отдельный маршрут","С1–С3"),
]

sheet("ЭОМ-03 / 04","Трассы проводки и группы щита",
      "Расположение линий в плане условное. Цвет обозначает направление, а не объединение цепей в один кабель.")
base()
for category,start,color,locations in TRUNKS:
    path([start,*locations],color,1.55,[4,2] if category=="С" else None)
for color,locations in BRANCHES:
    path(locations,color,.85,[4,2] if color==PLUM else None)
for point in [(5570,2360),(5570,2480),(5570,2300),(5570,2580),(5710,2315)]:
    path([Q,(Q[0],point[1]),point],INK,.7,[2,2])
mark(Q,"Щ?", "board",(5700,2450))
mark((5710,2240),"СКС", "data",(5820,2020))
for code,group,point,h,description,kind,l in POWER:
    mark(point,code,kind,l)
for code,points,group,desc in LIGHTS:
    for point in points:
        C.setFillColor(HexColor(OCHRE))
        C.circle(*at(point),2,stroke=0,fill=1)
for code,point,targets,desc in SWITCH:
    C.setFillColor(HexColor(PLUM))
    C.circle(*at(point),2,stroke=0,fill=1)
text(PX,670,"Ведомость групп",15,INK,True)
for i,(code,color,name,ends) in enumerate(GROUPS):
    y=642-i*32
    line((PX,y+3),(PX+12,y+3),color,1.6)
    text(PX+20,y,code,9,color,True)
    text(PX+63,y,name,9,INK)
    text(PX+63,y-12,ends,8,MUTE)
    line((PX,y-21),(W-40,y-21),GRID,.5)
text(PX,240,"Схема питания",11,INK,True)
for i,label in enumerate([
    "Существующий ввод → квартирный щит",
    "→ вводное и групповое защитное оборудование",
    "→ отдельные линии G01–G11 по ведомости",
]):
    text(PX,221-i*15,label,9,MUTE)
notes(40,222,"Что подтвердить до монтажа",
      ["Силовые магистрали запланированы в потолочной зоне с вертикальными опусками. Одна линия на схеме может показывать несколько раздельных цепей. СКС прокладывать отдельно от силовых трасс.",
       "Уточнить мощность, фазность, систему заземления, ввод и паспорта техники. По этим данным выбрать кабели, аппараты защиты, способ прокладки и состав щита.",
       "Согласовать проходы через стены и возможность крепления. До монтажа санузла проверить зоны, требуемую дифференциальную защиту и уравнивание потенциалов."])
text(PX,159,"Нормативные документы для проверки",10,INK,True)
for i,(label,url) in enumerate([
    ("СП 256.1325800.2016 с изменениями", "https://protect.gost.ru/sp/details/27f20b47-7456-496e-9e1d-8011ddb4a956"),
    ("ГОСТ Р 50571.7.701-2024: ванна и душ", "https://protect.gost.ru/gost/details/61b033d2-9c01-4f93-a4f8-304e536e2026"),
    ("ГОСТ Р 50571.5.52-2011: электропроводки", "https://protect.gost.ru/gost/details/9ad936e3-1370-4745-a211-ad1c7737bb68"),
]):
    y=142-i*14
    text(PX,y,label,8.5,BLUE)
    C.linkURL(url,(PX,y-3,PX+245,y+8),relative=0)
C.showPage()


def coordinate_table(x, y, title, items):
    text(x,y,title,15,INK,True)
    y-=23
    for dx,label in [(0,"Код"),(62,"X"),(118,"Z"),(174,"H"),(230,"Ориентир")]:
        text(x+dx,y,label,9,MUTE,True)
    y-=17
    for code,(u,v),h,note in items:
        for dx,label in [(0,code),(62,str(u)),(118,str(v)),(174,str(h))]:
            text(x+dx,y,label,9,TEAL if dx==0 else INK,dx==0)
        text(x+230,y,note,8.4,MUTE)
        line((x,y-5),(x+527,y-5),GRID,.45)
        y-=19
    return y


sheet("ЭОМ-04 / 04","Координаты точек для разметки",
      "X, Z — положение центра символа в плане. H — проектная высота от чистого пола или отметка потолка.")
rect(774, 153, 9, H-303, "#ffffff")
line((586, 176), (586, 673), GRID)
power_rows = [(code,point,h,description) for code,group,point,h,description,kind,l in POWER]
power_rows.extend((code,point,h,description) for code,point,h,description in DATA)
power_rows.append(("Щ?",Q,1450,"Предлагаемое место; привязать к вводу"))
lighting_rows = []
for code,points,group,desc in LIGHTS:
    for i,point in enumerate(points,1):
        h = {"Л4":"Под шкафом", "Л7":1950, "Л9":"По шахте"}.get(code,"Потолок")
        lighting_rows.append((code if len(points)==1 else f"{code}.{i}",point,h,desc))
lighting_rows.extend((code,point,900,targets) for code,point,targets,desc in SWITCH)
coordinate_table(40,676,"Розетки и оборудование",power_rows)
coordinate_table(615,676,"Освещение и управление",lighting_rows)
notes(40,192,"Как переносить на стены",
      ["Начало координат — верхний левый внутренний угол комнаты у стены с лоджией, как на ЭОМ-01. X направлен вправо, Z вниз. Отрицательное X — лоджия.",
       "Координаты относятся к эскизу. Перед переносом сверить чистовые плоскости, стыки мебели, зону открывания двери и фактическое расположение коммуникаций."], 1060)
C.showPage()
C.save()
print(OUTPUT)
