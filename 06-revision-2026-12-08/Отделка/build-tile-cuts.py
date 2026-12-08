from collections import Counter
from dataclasses import dataclass
from itertools import product
from math import ceil
from pathlib import Path
import json

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


HERE = Path(__file__).resolve().parent
MODEL = json.loads((HERE.parent / 'plan-76-3d-revised.oas.json').read_text(encoding='utf-8-sig'))
BOXES = {}
for room in MODEL['rooms']:
    points = room['boundary_polygon']['points']
    xs, zs = [p['x'] for p in points], [-p['y'] for p in points]
    BOXES[room['id']] = min(xs), min(zs), max(xs)-min(xs), max(zs)-min(zs)
BATH, HALL = BOXES['bath'], BOXES['hall']
DOOR = next(item for item in MODEL['openings'] if item['id'] == 'bath-door')['width_mm']
HEIGHT, DOOR_H = 2650, 2050
FLOOR_JOINT = 3
KERF = 3
FLOOR_URL = 'https://lemanapro.ru/rooms/kuhonnye-napolnye-pokrytiya/'
BATH_WALL_ARTICLE = '89416697'


@dataclass(frozen=True)
class Material:
    name: str
    sku: str
    w: int
    h: int
    count: int
    area: float
    price: int
    url: str


FLOOR = (
    Material('Гранде', '89132470', 400, 400, 10, 1.6, 948, FLOOR_URL),
    Material('Паоло', '89421501', 450, 450, 8, 1.62, 1066, FLOOR_URL),
)
WALL = (
    Material('Mersey Calacatta', '89405690', 400, 200, 15, 1.2, 815,
             'https://ufa.lemanapro.ru/rooms/vannaya-komnata/?page=2'),
    Material('Шайн 04', '89416697', 600, 250, 8, 1.2, 940,
             'https://lemanapro.ru/proekty/prirodnye-patterny-v-vannoy-komnate/'),
    Material('Дубай 02', '89454726', 600, 300, 8, 1.44, 952,
             'https://lemanapro.ru/proekty/collection-dubay/'),
)


def spans(length, tile, gap, phase):
    step = tile + gap
    return [(max(0, x), min(length, x+tile)) for x in range(phase % step-step, length, step)
            if max(0, x) < min(length, x+tile)]


def balanced(length, tile, gap):
    step = tile+gap
    spare = length % step
    # Center the joints if that leaves healthy edges, otherwise center a tile.
    return max((-(step-spare//2), -((step-spare)//2)),
               key=lambda phase: min(b-a for a, b in spans(length, tile, gap, phase)))


def grid(w, h, tw, th, gap, px, py, opening=None):
    pieces = []
    for (y, y1), (x, x1) in product(spans(h, th, gap, py), spans(w, tw, gap, px)):
        if opening and x < opening[0] and y1 > h-opening[1]:
            jamb, sill = opening[0], h-opening[1]
            # Some tiles at the corner need a notch. Keep two legs as distinct
            # pieces here, with a joint on the lintel, so the bill counts straight cuts.
            if y < sill:
                pieces.append((x, y, x1-x, sill-y))
            if x1 > jamb+gap:
                y2 = max(y, sill+gap)
                if y2 < y1:
                    pieces.append((jamb+gap, y2, x1-jamb-gap, y1-y2))
        else:
            pieces.append((x, y, x1-x, y1-y))
    return pieces


def bill(layout, w, h, rotate):
    counts = Counter((pw, ph) for surface in layout.values() for _, _, pw, ph in surface)
    used = counts[w, h]
    cuts = 0
    free = []
    required = sorted((size for size, n in counts.items() if size != (w, h) for _ in range(n)),
                      key=lambda size: (-size[0]*size[1], -max(size)))
    for pw, ph in required:
        orientations = [(pw, ph), (ph, pw)] if rotate else [(pw, ph)]
        fits = [(fw*fh-aw*ah, (aw != fw)+(ah != fh), i, aw, ah)
                for i, (fw, fh) in enumerate(free) for aw, ah in orientations if aw <= fw and ah <= fh]
        if fits:
            _, _, i, aw, ah = min(fits)
            fw, fh = free.pop(i)
        else:
            aw, ah = pw, ph
            fw, fh = w, h
            used += 1
        cuts += (aw != fw) + (ah != fh)
        # First choice cuts through the shorter span when material reuse is equivalent.
        splits = [((fw-aw-KERF, fh), (aw, fh-ah-KERF)),
                  ((fw, fh-ah-KERF), (fw-aw-KERF, ah))]
        best = max(splits, key=lambda pair: max(a*b for a, b in pair if a > 0 and b > 0)
                   if any(a > 0 and b > 0 for a, b in pair) else 0)
        free.extend((a, b) for a, b in best if min(a, b) > 0)
    area = sum(pw*ph*n for (pw, ph), n in counts.items())
    return used, cuts, (used*w*h-area)/1e6, counts


def option(material, name, w, h, layout, rotate):
    used, cuts, waste, counts = bill(layout, w, h, rotate)
    minimum = ceil(used/material.count)
    buy = ceil((used+max(2, ceil(used*.05)))/material.count)
    shortest = min(min(a, b) for pieces in layout.values() for _, _, a, b in pieces)
    return dict(material=material, name=name, cell=(w, h), layout=layout, used=used, cuts=cuts,
                waste=waste, counts=counts, minimum=minimum, buy=buy, shortest=shortest)


def floor_field(box, near, far, face_z, t):
    """Start full courses at `near` and clip away the wall outside the opening."""
    x0, _, width, _ = box
    depth = abs(far-near)
    inset = abs(face_z-near)
    starts_at_south = far < near
    opening_from = BATH[0]-x0
    opening_to = opening_from + 2*t + FLOOR_JOINT
    pieces, facing = [], []
    for (x, x1), (near_edge, far_edge) in product(
            spans(width, t, FLOOR_JOINT, opening_from), spans(depth, t, FLOOR_JOINT, 0)):
        at_door = opening_from <= x and x1 <= opening_to
        y = near_edge if at_door else max(near_edge, inset)
        if y >= far_edge:
            continue
        z = depth-far_edge if starts_at_south else y
        piece = (x, z, x1-x, far_edge-y)
        pieces.append(piece)
        if at_door and near_edge == 0:
            facing.append(piece)
    assert len(facing) == 2 and all(piece[2:] == (t, t) for piece in facing)
    return pieces, facing


def floor_options():
    mat, _ = FLOOR
    t, gap = mat.w, FLOOR_JOINT
    bath_face = BATH[1]+BATH[3]
    hall_face = HALL[1]
    result = []
    for name, bath_end, hall_start in [('Со стороны ванной', bath_face, bath_face+gap),
                                       ('Со стороны прихожей', hall_face-gap, hall_face)]:
        bath, bath_edges = floor_field(BATH, bath_end, BATH[1], bath_face, t)
        hall, hall_edges = floor_field(HALL, hall_start, HALL[1]+HALL[3], hall_face, t)
        assert [BATH[0]+p[0] for p in bath_edges] == [HALL[0]+p[0] for p in hall_edges]
        layout = {'ванная': bath, 'прихожая': hall}
        item = option(mat, name, t, t, layout, True)
        item.update(edges={'ванная': bath_edges, 'прихожая': hall_edges},
                    origins={'ванная': BATH[1], 'прихожая': hall_start},
                    seam=(bath_end+hall_start)/2)
        result.append(item)
    return result


def wall_options():
    result = []
    surfaces = {'Север · ванна': BATH[2], 'Восток · раковина': BATH[3],
                'Юг · дверь': BATH[2], 'Запад · стиральная машина': BATH[3]}
    for material in WALL:
        for direction, (w, h) in [('Горизонтально', (material.w, material.h)),
                                   ('Вертикально', (material.h, material.w))]:
            gap = 2
            centered = [balanced(length, tile, gap)
                        for length, tile in ((BATH[2], w), (BATH[3], w), (HEIGHT, h))]
            short, long, vertical = centered
            phases = [(short, long, short, vertical)]
            if material.sku == BATH_WALL_ARTICLE and direction == 'Горизонтально':
                phases.extend(product(
                    (short, 0, (BATH[2]-w) % (w+gap)),
                    (long, 0, (BATH[3]-w) % (w+gap)),
                    (short, DOOR+gap, DOOR-w),
                    (*range(0,h+gap,5), vertical),
                ))
            candidates = []
            for north, sides, south, rows in phases:
                layout = {name: grid(width, HEIGHT, w, h, gap, columns, rows, opening)
                          for (name, width), columns, opening in
                          zip(surfaces.items(), (north,sides,south,sides), (None,None,(DOOR,DOOR_H),None))}
                candidates.append(option(material, direction, w, h, layout, False))
            result.append(min(candidates, key=lambda p: (p['shortest'] < 80, p['buy'],
                                                         p['cuts'], p['waste'], -p['shortest'])))
    return result


def price(item):
    m = item['material']
    return round(item['buy']*m.area*m.price)


FLOORS, WALLS = floor_options(), wall_options()
F_SELECTED = min(FLOORS, key=lambda p: (p['buy']*p['material'].area, p['cuts'], p['waste'], price(p)))
W_SELECTED = next(p for p in WALLS if p['material'].sku == BATH_WALL_ARTICLE and p['name'] == 'Горизонтально')
W, H = landscape(A3)
INK, MUTE, EDGE, TAN = '#252f2c', '#53635d', '#c0cec7', '#896034'
pdfmetrics.registerFont(TTFont('Plan', r'C:\Windows\Fonts\arial.ttf'))
pdfmetrics.registerFont(TTFont('Bold', r'C:\Windows\Fonts\arialbd.ttf'))
C = Canvas(str(HERE / 'Квартира 76 - раскладка и раскрой плитки.pdf'), pagesize=(W,H), pageCompression=1)
C.setTitle('Квартира 76 · Раскладка и раскрой плитки')


def fmt(value, precision=2):
    return f'{value:,.{precision}f}'.replace(',', ' ').replace('.', ',')


def text(x,y,value,size=11,color=INK,bold=False,align='left'):
    C.setFont('Bold' if bold else 'Plan',size)
    C.setFillColor(HexColor(color))
    {'left': C.drawString, 'right': C.drawRightString, 'center': C.drawCentredString}[align](x,y,str(value))


def rect(x,y,w,h,fill,stroke=None):
    C.setFillColor(HexColor(fill))
    if stroke:
        C.setLineWidth(.5)
        C.setStrokeColor(HexColor(stroke))
    C.rect(x,y,w,h,fill=1,stroke=bool(stroke))


def line(x1,y1,x2,y2):
    C.setStrokeColor(HexColor(EDGE))
    C.setLineWidth(.7)
    C.line(x1,y1,x2,y2)


def wrap(x,y,value,width,size=10):
    row = ''
    for word in value.split():
        candidate = (row+' '+word).strip()
        if row and pdfmetrics.stringWidth(candidate,'Plan',size) > width:
            text(x,y,row,size,MUTE)
            y -= size+4
            row = word
        else:
            row = candidate
    if row:
        text(x,y,row,size,MUTE)
    return y-size-4


def sheet(number,title,subtitle):
    rect(0,H-10,W,10,TAN)
    text(39,H-43,'КВАРТИРА 76   /   ПЛИТКА И КЕРАМОГРАНИТ',11,TAN,True)
    text(39,H-88,title,34,INK,True)
    text(39,H-117,subtitle,12,MUTE)
    line(39,H-136,W-39,H-136)
    line(39,52,W-39,52)
    text(39,31,'Эскиз по плану застройщика. Размеры в мм, форматы номинальные. Обмер выполнить до заказа и резки.',10,MUTE)
    text(W-39,31,f'ПЛ-0{number} / 04',12,TAN,True,'right')


def tabulate(items, choice):
    columns = (53, 201, 318, 450, 565, 637, 710, 798, 880, 972, 1051)
    titles = ('Материал', 'Артикул / формат', 'Раскладка', '₽/м²', 'В работу', 'Резов', 'Отходы, м²',
              'Мин. кор.', 'Купить, кор.', 'Запас, шт.', 'Плитка, ₽')
    for x, title in zip(columns, titles):
        text(x,671,title,9.4,TAN,True)
    for index, item in enumerate(items):
        y = 639-index*29
        m = item['material']
        spare = item['buy']*m.count-item['used']
        rect(40,y-9,W-80,23,'#eee1ca' if item is choice else '#f6f6f1')
        values = (m.name, f'{m.sku} / {m.w//10}×{m.h//10}', item['name'], m.price, item['used'], item['cuts'],
                  fmt(item['waste']), item['minimum'],item['buy'], spare,fmt(price(item),0))
        for x,value in zip(columns,values):
            text(x,y,value,9.3,bold=item is choice)
        C.linkURL(m.url,(201,y-4,296,y+10),relative=0)


def drawing(x,y,w,h,scale,pieces,cell,labels=False,background=True,facing=()):
    if background:
        rect(x,y-h*scale,w*scale,h*scale,'#f4f4ef',EDGE)
    for dx,dy,pw,ph in pieces:
        cut = (pw,ph) != cell
        ax, ay = x+dx*scale, y-(dy+ph)*scale
        finish = '#c2dbcd' if (dx,dy,pw,ph) in facing else '#d4ac78' if cut else '#eee4d3'
        rect(ax,ay,pw*scale,ph*scale,finish,'#e0d6c6')
        if labels and cut and pw*scale >= 32 and ph*scale >= 13:
            text(ax+pw*scale/2,ay+ph*scale/2-2,f'{pw}×{ph}',6.4,INK,False,'center')


def floor_diagram(left,top,item,scale):
    m = item['material']
    depth = HALL[1]-BATH[3]
    rect(left+(BATH[0]-HALL[0])*scale,top-HALL[1]*scale,DOOR*scale,depth*scale,'#f4f4ef',EDGE)
    for name, (x,z,w,h) in [('ванная',BATH), ('прихожая',HALL)]:
        dx = left+(x-HALL[0])*scale
        rect(dx,top-(z+h)*scale,w*scale,h*scale,'#f4f4ef',EDGE)
        drawing(dx,top-item['origins'][name]*scale,w,h,scale,item['layout'][name],item['cell'],
                background=False,facing=item['edges'][name])
    seam_y = top-item['seam']*scale
    seam_start = left+(BATH[0]-HALL[0])*scale
    seam_end = seam_start+(2*m.w+FLOOR_JOINT)*scale
    C.setStrokeColor(HexColor('#247553'))
    C.setLineWidth(1.4)
    C.line(seam_start,seam_y,seam_end,seam_y)


def doorway_detail(left,top,item):
    scale = .22
    x = left+(BATH[0]-HALL[0])*scale
    y = top-61
    size = item['material'].w*scale
    gap = FLOOR_JOINT*scale
    for col, row in product(range(2),range(2)):
        rect(x+col*(size+gap),y-size-row*(size+gap),size,size,'#c2dbcd',EDGE)
        text(x+col*(size+gap)+size/2,y-size/2-row*(size+gap)-3,'400 × 400',10,INK,True,'center')
    y_joint = y-size-gap/2
    C.setStrokeColor(HexColor('#247553'))
    C.setLineWidth(1.5)
    C.line(x,y_joint,x+2*size+gap,y_joint)
    text(x,y+10,'ВАННАЯ',9,MUTE,True)
    text(x,y-2*size-gap-18,'ПРИХОЖАЯ',9,MUTE,True)
    text(x+2*size+gap+27,y_joint,'Шов 3 мм между заводскими кромками',11,'#247553',True)
    text(x+2*size+gap+27,y_joint-20,'Две номинальные плитки и шов — 803 мм',10,MUTE)


def floors_sheet():
    sheet(1,'Пол ванной и прихожей','Единая сетка через дверной проём · на стыке целые плитки · шов 3 мм')
    tabulate(FLOORS,F_SELECTED)
    m = F_SELECTED['material']
    text(45,556,f'{m.name} 40×40 см · шов {F_SELECTED["name"].lower()}',16,TAN,True)
    floor_diagram(75,526,F_SELECTED,.089)
    text(268,440,'Ванная 1800 × 2085',11,MUTE)
    text(268,266,'Прихожая 1890 × 1600',11,MUTE)
    text(268,333,'Проём 800 по плану',10,'#247553',True)
    text(462,556,'Узел стыка у двери',16,TAN,True)
    doorway_detail(460,543,F_SELECTED)
    wrap(462,268,'Целая плитка проходит глубину проёма 90 мм от края ряда. Зеленым отмечены '
         'четыре целые плитки, охристым — подрезки в остальных зонах.',670,11)
    wrap(462,211,'Две целые плитки 400 мм со швом 3 мм требуют 803 мм плюс зазоры. При недостаточном '
         'размере центрировать одну целую плитку по проёму и подрезать только боковые кромки у косяков. '
         'Заводские кромки поперёк проёма сохранить. Узел и расчёт см. на листе 30 альбома.',670,11)
    wrap(45,124,'В расчёт включены пол под ванной и шкафом, а также проход в дверном проёме. '
         'Цены по опубликованному каталогу, наличие в Барнауле не подтверждено. Для санузла '
         'проверить пригодность выбранного керамогранита для мокрого пола.',1070,10)
    C.showPage()


def walls_sheet():
    sheet(2,'Стены санузла','Три формата · две ориентации для каждого артикула · шов 2 мм')
    tabulate(WALLS,W_SELECTED)
    m = W_SELECTED['material']
    text(45,455,f'Выбор · {m.name} · {W_SELECTED["name"].lower()} · {W_SELECTED["buy"]} коробок',16,TAN,True)
    for i,(name,pieces) in enumerate(W_SELECTED['layout'].items()):
        x = 45+i*282
        width = BATH[2] if i%2 == 0 else BATH[3]
        text(x,421,name,11,INK,True)
        drawing(x,408,width,HEIGHT,.105,pieces,W_SELECTED['cell'],True)
        text(x,111,f'{width} × {HEIGHT}' + ('  /  проём 800 × 2050' if i==2 else ''),9,MUTE)
    wrap(45,88,'Высота потолка 2650 и проёма 2050 приняты для расчёта. Учтены стены за ванной. '
         'Экран ванны и облицовка откосов потребуют отдельного расчёта.',1095)
    C.showPage()


def cut_table(x,y,title,item):
    text(x,y,title,17,TAN,True)
    y -= 24
    summary = [(size,n) for size,n in sorted(item['counts'].items(),reverse=True) if size != item['cell']]
    text(x,y,f'Целых плиток в раскладке — {item["counts"][item["cell"]]} шт.',11)
    for i,((a,b),n) in enumerate(summary):
        col, row = divmod(i,17)
        dx, dy = x+col*166,y-28-row*17
        text(dx,dy,f'{a}×{b} мм',9)
        text(dx+129,dy,f'{n} шт.',9,bold=True,align='right')
        line(dx,dy-4,dx+129,dy-4)
    return len(summary)


def cuts_sheet():
    sheet(3,'Ведомость подрезки','Размеры и количество деталей для выбранных сеток. Кромки указаны как ширина × высота на схеме.')
    a = cut_table(46,646,'Пол · ' + F_SELECTED['material'].name,F_SELECTED)
    b = cut_table(590,646,'Стены · ' + W_SELECTED['material'].name,W_SELECTED)
    assert max(a,b) <= 51
    text(46,264,'Как читать расчёт',16,INK,True)
    wrap(46,238,'«В работу» — целые заготовки плюс плитки для подрезки. Резы — проходы диска по расчётной '
         'гильотинной схеме, включая повторное использование крупных обрезков. Пропил 3 мм. Для пола '
         'поворот обрезка допустили, для стен сохранили направление рисунка.',510,11)
    wrap(590,238,'«Отходы» — площадь заготовок в работе за вычетом площади уложенных деталей, без целого '
         'запаса. «Купить» округляет объём с запасом 5%, минимум две целые плитки. Цены ориентировочные '
         'за плитку, без доставки, расходных материалов и работ.',535,11)
    wrap(46,154,'Для стен принята горизонтальная раскладка 25×60 см. Сетка по высоте общая для всех стен. '
         'У двери детали, которые пересекают угол проёма, разделены для прямого раскроя. Крайние детали '
         'и высоту перемычки сверить после обмера.',1094,11)
    C.showPage()


def compare_sheet():
    sheet(4,'Альтернативные раскладки','Масштаб в пределах группы одинаковый · белые зоны на развёртке — дверной проём')
    for index, item in enumerate(FLOORS):
        x, y = 46+index*545, 666
        floor_diagram(x,y,item,.049)
        text(x+125,y-15,f'Шов {item["name"].lower()}',12,INK,True)
        text(x+125,y-36,f'{item["cuts"]} резов · {fmt(item["waste"])} м² отходов',10,MUTE)
        text(x+125,y-55,f'Закупка {item["buy"]} кор.',10,MUTE)
    text(46,458,'Стена с дверью 1800 × 2650 · отличие сеток на одном участке',16,INK,True)
    for index,item in enumerate(WALLS):
        col,row=divmod(index,2)
        x,y=46+col*372,400-row*170
        m=item['material']
        text(x,y+18,f'{m.name} {m.h//10}×{m.w//10} · {item["name"].lower()}',11,INK,True)
        drawing(x,y,BATH[2],HEIGHT,.047,item['layout']['Юг · дверь'],item['cell'])
        text(x+106,y-35,f'{item["cuts"]} резов по четырём стенам',10,MUTE)
        text(x+106,y-55,f'Отходы {fmt(item["waste"])} м²',10,MUTE)
        text(x+106,y-75,f'Закупка {item["buy"]} кор.',10,MUTE)
    C.showPage()


if __name__ == '__main__':
    floors_sheet()
    walls_sheet()
    cuts_sheet()
    compare_sheet()
    C.save()
    floor_grid = dict(article=F_SELECTED['material'].sku, size_mm=F_SELECTED['material'].w,
                      hall=F_SELECTED['layout']['прихожая'], bath=F_SELECTED['layout']['ванная'],
                      origins_z_mm={'hall': F_SELECTED['origins']['прихожая'],
                                    'bath': F_SELECTED['origins']['ванная']},
                      doorway=dict(x=BATH[0],z=BATH[3],width=DOOR,depth=HALL[1]-BATH[3],seam=F_SELECTED['seam']),
                      bath_walls=dict(article=W_SELECTED['material'].sku, name=W_SELECTED['material'].name,
                                      url=W_SELECTED['material'].url, height=HEIGHT, tile_mm=W_SELECTED['cell'],
                                      boxes=W_SELECTED['buy'], pack_m2=W_SELECTED['material'].area,
                                      planes=dict(zip(('north','east','south','west'),W_SELECTED['layout'].values()))))
    (HERE/'floor-tile-grid.json').write_text(json.dumps(floor_grid,indent=2)+'\n',encoding='utf-8')
    for r in [*FLOORS,*WALLS]:
        print(r['material'].sku, r['name'].encode('unicode_escape').decode(),
              *(r[k] for k in ('buy','used','cuts','waste','shortest')), price(r),
              '*' if r is F_SELECTED or r is W_SELECTED else '')
