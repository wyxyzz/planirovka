from ast import Assign, Name, literal_eval, parse
from pathlib import Path
import json
from math import hypot

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODEL = json.loads((ROOT / 'plan-76-3d-revised.oas.json').read_text(encoding='utf-8-sig'))
LEGACY = parse((HERE / 'build-electrical.py').read_text(encoding='utf-8-sig'))
TABLES = {
    node.targets[0].id: literal_eval(node.value)
    for node in LEGACY.body if isinstance(node, Assign) and isinstance(node.targets[0], Name)
    and node.targets[0].id in {'POWER', 'DATA', 'LIGHTS', 'SWITCH'}
}
ZONES = {'room': ('Комната и кухня', '#116451', '#eef6ef'),
         'bath': ('Санузел', '#225b91', '#eaf3fb'),
         'hall': ('Прихожая', '#92531d', '#fbf0df')}
INK, MUTE, RULE = '#202d2c', '#4f615e', '#ccd9d3'
LIGHT, SWITCH = '#986100', '#753b84'


def point(code, xyz, side, kind, zone, description):
    return dict(zip(('x', 'z', 'h'), xyz), id=code, side=side, kind=kind,
                zone=zone, description=description)


def wall_points():
    power, switches = [], []
    for code, _, (x, z), h, description, kind, _ in TABLES['POWER']:
        zone = 'room'
        if code == 'Р5':
            z, side, zone = 2175, 'south', 'hall'
        elif code == 'Б1':
            x, side, zone = 4475, 'east', 'bath'
        elif code == 'Б2':
            z, side, zone = 2085, 'north', 'bath'
        elif code in {'Р1', 'Р2', 'К3'}:
            z, side = 3775, 'north'
        elif code.startswith('К'):
            x, side = 4385, 'west'
        else:
            z, side = 0, 'south'
        power.append(point(code, (x, z, h), side, kind, zone, description))
    for code, (x, _), h, description in TABLES['DATA']:
        zone = 'room' if code == 'С1' else 'hall'
        power.append(point(code, (x, 0 if zone == 'room' else 2175, h),
                           'south', 'data', zone, description))
    for code, (x, z), controls, description in TABLES['SWITCH']:
        zone = 'hall' if code in {'В1', 'В4'} else 'room'
        if code in {'В1', 'В4'}:
            z, side = 2175, 'south'
        elif code == 'В2':
            x, z, side = 475, 3775, 'north'
        elif code == 'В3':
            x, side = 4385, 'west'
        elif code == 'В5':
            x, side = 0, 'east'
        else:
            z, side = 0, 'south'
        switches.append(dict(point(code, (x, z, 900), side, 'switch', zone, description), controls=controls))
    panel = point('ЩЭ', (6275, 3375, 1500), 'west', 'panel', 'hall', 'Щит с автоматами и УЗО')
    return power, switches, panel


def ceiling_points():
    result = []
    for code, pairs, _, description in TABLES['LIGHTS']:
        if code == 'Л6':
            pairs = [(5000, 1310), (5510, 1600)]
            description = 'Общий свет санузла, две точки'
        for index, (x, z) in enumerate(pairs, 1):
            height, side, kind = 'потолок', '', 'light'
            if code == 'Л4':
                height, kind = 1450, 'strip'
            elif code == 'Л7':
                x, height, side = 6275, 1950, 'west'
            elif code == 'Л8':
                x, height, side = -1070, 2000, 'east'
            elif code == 'Л9':
                height, kind = 'по вентканалу', 'reserve'
            ident = f'{code}.{index}' if len(pairs) > 1 else code
            result.append(dict(point(ident, (x, z, height), side, kind, '', description), family=code))
    return result


POWER, SWITCHES, PANEL = wall_points()
LIGHTS = ceiling_points()
W, H = landscape(A3)
S = .093
pdfmetrics.registerFont(TTFont('Plan', r'C:\Windows\Fonts\arial.ttf'))
pdfmetrics.registerFont(TTFont('Bold', r'C:\Windows\Fonts\arialbd.ttf'))
C = Canvas(str(HERE / 'Квартира 76 - электрика и свет v2.pdf'), pagesize=(W, H), pageCompression=1)
C.setTitle('Квартира 76 · Электрика и свет · Редакция 2')


def text(x, y, value, size=11, color=INK, bold=False, align='left'):
    C.setFillColor(HexColor(color))
    C.setFont('Bold' if bold else 'Plan', size)
    {'left': C.drawString, 'center': C.drawCentredString, 'right': C.drawRightString}[align](x, y, str(value))


def rect(x, y, w, h, fill):
    C.setFillColor(HexColor(fill))
    C.rect(x, y, w, h, fill=1, stroke=0)


def line(x1, y1, x2, y2, color=RULE, width=1, dash=()):
    C.setStrokeColor(HexColor(color))
    C.setLineWidth(width)
    C.setDash(dash)
    C.line(x1, y1, x2, y2)
    C.setDash([])


def wrapped(x, y, value, width, size=10, color=MUTE):
    row = ''
    for word in value.split():
        next_row = (row + ' ' + word).strip()
        if row and pdfmetrics.stringWidth(next_row, 'Plan', size) > width:
            text(x, y, row, size, color)
            y -= size + 4
            row = word
        else:
            row = next_row
    if row:
        text(x, y, row, size, color)
    return y - size - 4


def sheet(index, title, subtitle):
    rect(0, H-10, W, 10, '#116451')
    text(39, H-44, 'КВАРТИРА 76   /   ЭЛЕКТРИКА И СВЕТ   /   РЕДАКЦИЯ 2', 11, '#116451', True)
    text(39, H-91, title, 33, bold=True)
    text(39, H-119, subtitle, 12, MUTE)
    line(39, H-137, W-39, H-137)
    line(39, 60, W-39, 60)
    text(39, 36, 'Эскиз для согласования с электриком. Размеры в мм от чистовых поверхностей.', 10, MUTE)
    text(W-39, 35, f'ЭОМ-0{index} / 03', 13, '#116451', True, 'right')


def at(x, z):
    return 154 + x*S, 609 - z*S


def drawing_line(a, b, color=INK, width=1, dash=()):
    line(*at(*a), *at(*b), color, width, dash)


def dim(a, b, label):
    p, q = at(*a), at(*b)
    line(*p, *q)
    for x, y in (p, q):
        line(x-3, y-3, x+3, y+3, MUTE, .65)
    if a[0] == b[0]:
        C.saveState()
        C.translate(p[0] + 12, (p[1]+q[1])/2)
        C.rotate(90)
        text(0, 0, label, 9, MUTE, True, 'center')
        C.restoreState()
    else:
        text((p[0]+q[0])/2, p[1]+6, label, 9, MUTE, True, 'center')


def plan():
    for obj, key in [(r, 'boundary_polygon') for r in MODEL['rooms']] + [(f, 'footprint') for f in MODEL['furniture']]:
        coords = obj[key]['points']
        xs, zs = [p['x'] for p in coords], [-p['y'] for p in coords]
        color = '#e0e6df' if key == 'footprint' else ZONES.get(obj['id'], ZONES['room'])[2]
        rect(*at(min(xs), max(zs)), (max(xs)-min(xs))*S, (max(zs)-min(zs))*S, color)
    for wall in MODEL['walls']:
        a, b = wall['from'], wall['to']
        span = hypot(b['x']-a['x'], b['y']-a['y'])

        def along(t):
            return a['x'] + (b['x']-a['x'])*t/span, -a['y'] - (b['y']-a['y'])*t/span

        start = 0
        openings = sorted((o for o in MODEL['openings'] if o['in_wall'] == wall['id']),
                          key=lambda o: o['position_along_wall_mm'])
        for opening in openings:
            end = opening['position_along_wall_mm']
            drawing_line(along(start), along(end), width=2)
            start = end + opening['width_mm']
            if opening['opening_type'] == 'window':
                drawing_line(along(end), along(start), ZONES['bath'][1], 1.4)
        drawing_line(along(start), along(span), width=2)
    # The model places the bathroom south reference on the hall face of the wall.
    drawing_line((5275, 2085), (6275, 2085), width=1.1)
    drawing_line((4475, 0), (4475, 2085), width=1.1)
    for a, b in MODEL['metadata']['door_leaves']:
        drawing_line(a, b, MUTE, .7, (3, 2))
    for x, z, label in [(1100, 1370, 'КОМНАТА'), (3690, 2150, 'КУХНЯ'), (5355, 865, 'САНУЗЕЛ'),
                        (5160, 2930, 'ПРИХОЖАЯ'), (-525, 1830, 'ЛОДЖИЯ')]:
        text(*at(x, z), label, 9, MUTE, True, 'center')
    dim((0, -350), (3035, -350), '3035')
    dim((3035, -350), (4385, -350), '1350')
    dim((4385, -350), (6275, -350), '1890')
    dim((6510, 0), (6510, 2085), '2085')
    dim((6510, 2175), (6510, 3775), '1600')
    dim((0, 4080), (6275, 4080), '6275')
    text(*at(0, 4395), '0/0 — верхний левый угол комнаты. X вправо, Z вниз, H от чистого пола.', 10, MUTE)


def marker(item, color, offset=(0, 15)):
    x, y = at(item['x'], item['z'])
    dx, dy = offset
    line(x, y, x+dx, y+dy, color, .75)
    C.setFillColor(HexColor(color))
    C.circle(x, y, 3, fill=1, stroke=0)
    label = item['id']
    width = max(22, pdfmetrics.stringWidth(label, 'Bold', 9) + 10)
    rect(x+dx-width/2, y+dy-7, width, 14, color)
    text(x+dx, y+dy-3, label, 9, '#ffffff', True, 'center')


def schedule_heading(y, label, color):
    rect(785, y-6, 362, 23, '#f1f5f2')
    text(792, y, label, 12, color, True)
    text(1138, y, 'X  /  Z  /  H', 9, MUTE, True, 'right')


def schedule_row(y, item, color, note=None):
    text(792, y, item['id'], 9.8, color, True)
    description = note if note is not None else item['description'].split(':')[0]
    text(829, y, description, 8.6)
    text(1138, y, f"{item['x']} / {item['z']} / {item['h']}", 9, color, True, 'right')
    line(791, y-5, 1144, y-5, width=.4)


POWER_LABELS = {
    'Р1': '2 розетки у дивана', 'Р2': '2 розетки у столика', 'Р3': '3 розетки за ТВ-тумбой',
    'Р4': '2 розетки у обеденного стола', 'Р5': 'Одна розетка у входа', 'Р6': 'Резерв кондиционера',
    'Р7': 'Резерв привода шторы', 'К1': '2 розетки над столешницей', 'К2': '2 розетки над крайней тумбой',
    'С1': '2×RJ-45 для ТВ', 'С2': 'Ввод интернета / роутер', 'С3': 'Домофон', 'Б2': 'Резервная розетка',
}
POWER_OFFSETS = {'К1':(-35, -1), 'К4':(34, 12), 'К2':(-31, -18), 'К5':(31, -4),
                 'К6':(-35, 1), 'К7':(29, 10), 'К8':(-39, -7), 'Р5':(30, -47),
                 'С2':(0, -18), 'С3':(21, -28), 'Б1':(20, 14), 'Б2':(16, 19), 'ЩЭ':(-27, 16)}


def power_sheet():
    sheet(1, 'Розетки, выводы и щит', 'Привязки к стенам и высоты каждой точки указаны справа на этом же листе.')
    plan()
    for item in [*POWER, PANEL]:
        marker(item, ZONES[item['zone']][1], POWER_OFFSETS.get(item['id'], (0, 17)))
    y = 669
    for zone, (name, color, _) in ZONES.items():
        schedule_heading(y, name, color)
        y -= 24
        for item in [p for p in [*POWER, PANEL] if p['zone'] == zone]:
            schedule_row(y, item, color, POWER_LABELS.get(item['id']))
            y -= 17
        y -= 19
    rect(39, 83, 704, 86, '#fbf0df')
    text(52, 146, 'ЩЭ  ·  справа от входной двери, если смотреть из комнаты  ·  H ≈ 1500', 13, '#784312', True)
    wrapped(52, 124, 'Отметка на плане условно в 200 мм от края проёма. Точную привязку и габарит щита '
            'уточнить на обмере. Шкаф укорочен до 1250 мм. До стены щита оставлена свободная зона 605 мм '
            'по плану. Открывание дверцы и доступ проверить до заказа мебели.', 670)
    wrapped(792, 158, 'Б1 и Б2 согласовать после проверки зон ванны. К4 и К5 привязать к доступным '
            'секциям у техники, К6 — по выбранной панели. Для С3 сверить систему дома.', 352, 9)
    C.showPage()


def light_sheet():
    sheet(2, 'Светильники и выключатели', 'На схеме и в ведомостях подписаны одни и те же точки. Связи с клавишами указаны в нижней таблице.')
    plan()
    offsets = {'Л3.1':(0, 17), 'Л4.1':(22, 10), 'Л4.2':(-30, 4), 'В1':(4, -18),
               'В3':(19, -17), 'Л6.1':(0, 17), 'Л6.2':(0, -17), 'Л7':(-24, 18), 'Л9':(-22, 17)}
    for item in LIGHTS:
        marker(item, LIGHT if item['kind'] != 'reserve' else MUTE, offsets.get(item['id'], (0, 17)))
    for item in SWITCHES:
        marker(item, SWITCH, offsets.get(item['id'], (0, 17)))
    schedule_heading(666, 'Светильники и точки вывода', LIGHT)
    names = {'Л1':'Общий свет комнаты', 'Л2':'Подвес над столом', 'Л3':'Потолочные споты кухни',
             'Л4':'Края подсветки столешницы', 'Л5':'Потолочные споты прихожей', 'Л6':'Потолочный свет ванной',
             'Л7':'Свет над зеркалом', 'Л8':'Бра лоджии, опция', 'Л9':'Вентилятор, резерв'}
    for index, item in enumerate(LIGHTS):
        schedule_row(642-index*17, item, LIGHT, names[item['family']])
    schedule_heading(384, 'Выключатели и группы света', SWITCH)
    for index, item in enumerate(SWITCHES):
        schedule_row(358-index*22, item, SWITCH, item['controls'])
    rect(39, 83, 704, 86, '#f3edf5')
    text(52, 146, 'В1 + В2 управляют Л1 из двух мест', 13, SWITCH, True)
    wrapped(52, 124, 'В4 расположен снаружи ванной. Схему управления резервом Л9 согласовать отдельно. '
            'Л4 — края одной непрерывной линии подсветки. Высота Л4 и Л7 эскизная, уточнить по мебели.', 670)
    wrapped(792, 194, 'Л6.1 и Л6.2 добавлены для более ровного света. Проверить положение Л6 и Л7 '
            'относительно зон ванны и сверить допустимую глубину встройки Л6.', 352, 9)
    C.showPage()


def catalogue_sheet():
    sheet(3, 'Спецификация светильников', 'Каталог Лемана ПРО  ·  артикулы кликабельны  ·  тёплый белый свет 2700–3000 К')
    room_url = 'https://spb.lemanapro.ru/rooms/osveshchenie-dlya-prihozhey/'
    bath_url = 'https://lemanapro.ru/proekty/svetlaya-vannaya-komnata-v-mramornoy-plitke-s-derevyannymi-akcentami/'
    kitchen_url = 'https://lemanapro.ru/journal/kakoj-svet-nuzhen-na-kuhne/'
    products = [
        ('Л1', 'Inspire City, 3 спота, античная бронза', '82389955', '1 шт.', 'E14 × 3',
         'Общий свет комнаты, LED 2700–3000 К', room_url),
        ('Л2', 'Reluce 53002, белый подвес', '92058961', '1 шт.', 'GX53 × 1',
         'Подвес над обеденным столом, 2700–3000 К', 'https://lemanapro.ru/rooms/osveshchenie-dlya-prihozhey/?page=14'),
        ('Л3, Л5', 'Ritter Arton 59942 5, белый', '83978828', '5 шт.', 'GX53 × 1',
         '3 на кухне + 2 в прихожей, 3000 К', kitchen_url),
        ('Л4', 'Apeyron, LED-лента 24 В, 3 м', '92633197', '1 рулон', 'LED 3000 К',
         'Одна сменная лента, отдельный доступный драйвер', 'https://cdn.lemanapro.ru/lmru/image/upload/v1763626238/lmcode/dYuqIU3JgUi_2tXStR4yBQ/92633197_ins.pdf#page=2'),
        ('Л6', 'Novotech 370784, встраиваемый, IP44', '83986040', '2 шт.', 'GU10 × 1',
         'Ванная, место и IP сверить по зонам', bath_url),
        ('Л7', 'Inspire Doli, белый влагозащищённый спот', '82666404', '1 шт.', 'GU10 × 3',
         'Свет у зеркала, проверить монтаж и зоны', 'https://krasnodar.lemanapro.ru/rooms/osveshcheniya-dlya-domashnego-ofisa/'),
        ('Л8', 'Inspire Peterburg, уличное бра IP44', '12968676', '1 шт.', 'E27 × 1',
         'Опция для лоджии, проверить условия эксплуатации', 'https://cdn.lemanapro.ru/lmru/image/upload/v1596461803/lmcode/rbAaeoVLt0KBUP_84QXKWg/12968676_ins.pdf#page=3'),
    ]
    for x, label in zip((53, 125, 456, 557, 665, 830), ('Код', 'Модель', 'Артикул', 'Количество', 'Источник света', 'Применение')):
        text(x, 654, label, 11, '#116451', True)
    for index, (code, name, sku, quantity, base, use, url) in enumerate(products):
        y = 616-index*55
        rect(40, y-19, W-80, 42, '#f2f6f3' if index % 2 == 0 else '#fafbf9')
        for x, value in zip((53, 125, 456, 557, 665, 830), (code, name, sku, quantity, base, use)):
            text(x, y, value, 10.4, '#116451' if x in {53, 456} else INK, x in {53, 456})
        C.linkURL(url, (452, y-4, 523, y+12), relative=0)
    text(42, 220, 'Лампы обслуживаются отдельно', 16, bold=True)
    wrapped(42, 195, 'По списку нужно 3 лампы E14, 6 GX53, 5 GU10 и 1 E27 для лоджии, если она включена. '
            'Подберите LED с подходящими габаритами и допустимой мощностью. У Л4 отдельно заменяются лента и драйвер.', 540, 11)
    text(630, 220, 'Перед закупкой', 16, bold=True)
    wrapped(630, 195, 'Проверить наличие в Барнауле, комплектность, установочную глубину Л6 и степень защиты '
            'оборудования в фактических зонах санузла. Л9 обозначает резерв вентиляции.', 512, 11)
    text(630, 123, 'ГОСТ Р 50571.7.701-2024 · помещения с ванной или душем', 10, '#116451')
    C.linkURL('https://protect.gost.ru/gost/details/61b033d2-9c01-4f93-a4f8-304e536e2026',
              (630, 120, 930, 136), relative=0)
    C.showPage()


if __name__ == '__main__':
    power_sheet()
    light_sheet()
    catalogue_sheet()
    C.save()
    (HERE / 'electrical-points-v2.json').write_text(json.dumps(
        {'panel': PANEL, 'power': POWER, 'switches': SWITCHES, 'lights': LIGHTS},
        indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
