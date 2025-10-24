"""
Planarity Nexus — The Untangled Graph Challenge (Python / Pygame)
Single-file implementation (rendering, input, logic, AI solver, scoring)

Run:
    pip install pygame
    python planarity_nexus.py
"""

import pygame
import sys
import math
import random
import time

pygame.init()
pygame.display.set_caption("Planarity Nexus — The Untangled Graph Challenge")

# ---------- Config ----------
WIDTH, HEIGHT = 1100, 650
CANVAS_W, CANVAS_H = 800, 650  # game canvas area
UI_W = WIDTH - CANVAS_W
FPS = 60
NODE_RADIUS = 14
NODE_COLOR = (255, 255, 255)
NODE_BORDER = (40, 40, 40)
EDGE_CLEAR = (60, 180, 75)   # greenish
EDGE_CROSS = (230, 80, 80)   # red-ish
BG_COLOR = (250, 250, 250)
FONT = pygame.font.SysFont("Arial", 16)
BIGFONT = pygame.font.SysFont("Arial", 20)

screen = pygame.display.set_mode((WIDTH, HEIGHT))

# ---------- Geometry / Intersection ----------
EPS = 1e-9

def orient(a, b, c):
    """2D orientation (cross product)"""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

def on_segment(a, b, c):
    """Return True if point b is on segment ac"""
    return min(a[0], c[0]) - EPS <= b[0] <= max(a[0], c[0]) + EPS and \
           min(a[1], c[1]) - EPS <= b[1] <= max(a[1], c[1]) + EPS

def segment_intersect(a, b, c, d):
    """
    Robust segment intersection test.
    Excludes intersections at shared endpoints (treated as non-crossing).
    a,b,c,d are (x,y).
    """
    # shared endpoints -> not considered crossing
    if (almost_same(a, c) or almost_same(a, d) or almost_same(b, c) or almost_same(b, d)):
        return False

    o1 = orient(a, b, c)
    o2 = orient(a, b, d)
    o3 = orient(c, d, a)
    o4 = orient(c, d, b)

    if o1 * o2 < 0 and o3 * o4 < 0:
        return True
    # colinear checks
    if abs(o1) < EPS and on_segment(a, c, b): return True
    if abs(o2) < EPS and on_segment(a, d, b): return True
    if abs(o3) < EPS and on_segment(c, a, d): return True
    if abs(o4) < EPS and on_segment(c, b, d): return True
    return False

def almost_same(p, q):
    return abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6

def count_crossings(nodes, edges):
    """
    Return a tuple (total_crossings, edge_involved_set)
    total_crossings counts each pair once.
    edge_involved_set contains indices of edges that take part in >=1 crossing.
    """
    total = 0
    involved = set()
    for i in range(len(edges)):
        u1, v1 = edges[i]
        a = nodes[u1]['pos']; b = nodes[v1]['pos']
        for j in range(i+1, len(edges)):
            u2, v2 = edges[j]
            # skip if shared endpoint
            if u1 in (u2, v2) or v1 in (u2, v2): continue
            c = nodes[u2]['pos']; d = nodes[v2]['pos']
            if segment_intersect(a, b, c, d):
                total += 1
                involved.add(i); involved.add(j)
    return total, involved

# ---------- Graph model & generators ----------
def generate_k5(center=(CANVAS_W//2, CANVAS_H//2), radius=160):
    nodes = []
    edges = []
    for i in range(5):
        ang = (i / 5.0) * math.tau
        x = center[0] + math.cos(ang) * radius
        y = center[1] + math.sin(ang) * radius
        nodes.append({'id': i, 'pos': [x, y]})
    for i in range(5):
        for j in range(i+1, 5):
            edges.append((i, j))
    return nodes, edges

def generate_k33(center=(CANVAS_W//2, CANVAS_H//2), offset=80):
    nodes = []
    edges = []
    # partition A (0..2) left side
    for i in range(3):
        nodes.append({'id': i, 'pos': [center[0] - offset, center[1] - offset + i * offset]})
    # partition B (3..5) right side
    for i in range(3):
        nodes.append({'id': i+3, 'pos': [center[0] + offset, center[1] - offset + i * offset]})
    for a in range(3):
        for b in range(3, 6):
            edges.append((a, b))
    return nodes, edges

def generate_random_graph(n=9, density=0.28):
    nodes = []
    edges = []
    for i in range(n):
        nodes.append({'id': i, 'pos': [random.uniform(60, CANVAS_W-60), random.uniform(60, CANVAS_H-60)]})
    for i in range(n):
        for j in range(i+1, n):
            if random.random() < density:
                edges.append((i, j))
    # ensure connectivity roughly (add chain)
    for i in range(n-1):
        if (i, i+1) not in edges and (i+1, i) not in edges:
            edges.append((i, i+1))
    return nodes, edges

# ---------- Scoring ----------
def calculate_score(moves, elapsed_seconds, nodes, edges):
    # complexity factor based on node count
    complexity_factor = max(1, len(nodes) / 5.0)
    base = max(10, round(100 * min(1, complexity_factor / 4)))
    move_penalty = moves * 1.2
    time_penalty = elapsed_seconds * 0.5
    # aesthetic: variance of edge lengths
    lengths = []
    for (u, v) in edges:
        a = nodes[u]['pos']; b = nodes[v]['pos']
        lengths.append(math.hypot(a[0]-b[0], a[1]-b[1]))
    if lengths:
        mean = sum(lengths)/len(lengths)
        variance = sum((l-mean)**2 for l in lengths)/len(lengths)
        aest_bonus = max(0, 20 - math.sqrt(variance))
    else:
        aest_bonus = 0
    raw = base + aest_bonus - move_penalty - time_penalty
    score = max(0, min(100, round(raw)))
    return score

# ---------- Simple UI button ----------
class Button:
    def __init__(self, rect, text):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = (230, 230, 230)

    def draw(self, surf):
        pygame.draw.rect(surf, self.color, self.rect)
        pygame.draw.rect(surf, (200,200,200), self.rect, 2)
        txt = FONT.render(self.text, True, (20,20,20))
        tw, th = txt.get_size()
        surf.blit(txt, (self.rect.x + (self.rect.width - tw)//2, self.rect.y + (self.rect.height - th)//2))

    def is_hover(self, pos):
        return self.rect.collidepoint(pos)

# ---------- AI Solver (Fruchterman-Reingold style) ----------
class AutoSolver:
    def __init__(self):
        self.running = False
        self.iter = 0
        self.max_iter = 2000
        self.k = None  # ideal distance
        self.temp = None

    def start(self, nodes, edges):
        self.running = True
        self.iter = 0
        n = len(nodes)
        area = CANVAS_W * CANVAS_H
        self.k = math.sqrt(area / max(1, n))
        self.max_iter = 800 + n * 200  # scale with size
        self.temp = max(5.0, self.k/5.0)

    def step(self, nodes, edges):
        if not self.running: return False
        n = len(nodes)
        disp = [[0.0, 0.0] for _ in range(n)]
        # repulsion
        for i in range(n):
            for j in range(i+1, n):
                dx = nodes[i]['pos'][0] - nodes[j]['pos'][0]
                dy = nodes[i]['pos'][1] - nodes[j]['pos'][1]
                dist = math.hypot(dx, dy) + 1e-6
                force = (self.k * self.k) / dist
                ux = dx / dist; uy = dy / dist
                disp[i][0] += ux * force; disp[i][1] += uy * force
                disp[j][0] -= ux * force; disp[j][1] -= uy * force
        # attraction
        for (u, v) in edges:
            dx = nodes[u]['pos'][0] - nodes[v]['pos'][0]
            dy = nodes[u]['pos'][1] - nodes[v]['pos'][1]
            dist = math.hypot(dx, dy) + 1e-6
            force = (dist * dist) / self.k
            ux = dx / dist; uy = dy / dist
            disp[u][0] -= ux * force; disp[u][1] -= uy * force
            disp[v][0] += ux * force; disp[v][1] += uy * force
        # apply displacement
        for i in range(n):
            dx = disp[i][0]; dy = disp[i][1]
            capx = max(-self.temp, min(self.temp, dx))
            capy = max(-self.temp, min(self.temp, dy))
            nodes[i]['pos'][0] += capx
            nodes[i]['pos'][1] += capy
            # clamp within canvas
            nodes[i]['pos'][0] = max(NODE_RADIUS+4, min(CANVAS_W - NODE_RADIUS - 4, nodes[i]['pos'][0]))
            nodes[i]['pos'][1] = max(NODE_RADIUS+4, min(CANVAS_H - NODE_RADIUS - 4, nodes[i]['pos'][1]))
        # cool down
        self.iter += 1
        self.temp *= 0.995
        if self.iter >= self.max_iter:
            self.running = False
        return True

    def stop(self):
        self.running = False

# ---------- Hint logic ----------
def hint_nudge(nodes, edges):
    """
    Find node involved in most crossings and nudge it towards
    average of its neighbors (moves it halfway).
    """
    _, involved_edges = count_crossings(nodes, edges)
    if not involved_edges:
        return False
    incidence = {}
    for idx in involved_edges:
        u, v = edges[idx]
        incidence[u] = incidence.get(u, 0) + 1
        incidence[v] = incidence.get(v, 0) + 1
    if not incidence:
        return False
    # pick node with highest incidence
    best_node = max(incidence.items(), key=lambda kv: kv[1])[0]
    # compute neighbor centroid
    neighbors = [v for (u,v) in edges if u==best_node] + [u for (u,v) in edges if v==best_node]
    if not neighbors:
        return False
    avgx = sum(nodes[n]['pos'][0] for n in neighbors)/len(neighbors)
    avgy = sum(nodes[n]['pos'][1] for n in neighbors)/len(neighbors)
    sx, sy = nodes[best_node]['pos']
    # move halfway
    newx = sx + (avgx - sx) * 0.5
    newy = sy + (avgy - sy) * 0.5
    # clamp
    newx = max(NODE_RADIUS+4, min(CANVAS_W - NODE_RADIUS - 4, newx))
    newy = max(NODE_RADIUS+4, min(CANVAS_H - NODE_RADIUS - 4, newy))
    nodes[best_node]['pos'][0] = newx
    nodes[best_node]['pos'][1] = newy
    return True

# ---------- Main Game Class ----------
class PlanarityGame:
    def __init__(self):
        self.nodes, self.edges = generate_k5()
        self.moves = 0
        self.start_time = time.time()
        self.dragging = None
        self.drag_offset = (0,0)
        self.solver = AutoSolver()
        self.score = 0
        # UI buttons
        self.buttons = []
        self._make_ui()

    def _make_ui(self):
        pad = 10
        w = UI_W - 2*pad
        x0 = CANVAS_W + pad
        y = 20
        h = 36
        self.btn_reset = Button((x0, y, w, h), "🔁 Reset Positions")
        y += h + 8
        self.btn_k5 = Button((x0, y, w, h), "Generate K₅")
        y += h + 8
        self.btn_k33 = Button((x0, y, w, h), "Generate K₃,₃")
        y += h + 8
        self.btn_rand = Button((x0, y, w, h), "Generate Random")
        y += h + 8
        self.btn_hint = Button((x0, y, w, h), "💡 AI Hint")
        y += h + 8
        self.btn_auto = Button((x0, y, w, h), "🤖 Auto Solve")
        y += h + 8
        self.btn_stop = Button((x0, y, w, h), "⏹ Stop Solver")
        self.buttons = [self.btn_reset, self.btn_k5, self.btn_k33, self.btn_rand, self.btn_hint, self.btn_auto, self.btn_stop]

    def reset_positions(self):
        for n in self.nodes:
            n['pos'][0] = random.uniform(60, CANVAS_W-60)
            n['pos'][1] = random.uniform(60, CANVAS_H-60)
        self.start_time = time.time()
        self.moves = 0

    def generate_k5(self):
        self.nodes, self.edges = generate_k5()
        self.start_time = time.time(); self.moves = 0

    def generate_k33(self):
        self.nodes, self.edges = generate_k33()
        self.start_time = time.time(); self.moves = 0

    def generate_random(self):
        n = random.randint(6, 12)
        self.nodes, self.edges = generate_random_graph(n=n, density=0.28)
        self.start_time = time.time(); self.moves = 0

    def ai_hint(self):
        changed = hint_nudge(self.nodes, self.edges)
        if changed:
            self.moves += 1

    def ai_start(self):
        self.solver.start(self.nodes, self.edges)

    def ai_stop(self):
        self.solver.stop()

    def update(self, dt):
        # run solver some steps per update to animate
        if self.solver.running:
            # perform multiple internal steps per frame for speed, but keep UI updates frequent
            for _ in range(2):
                self.solver.step(self.nodes, self.edges)

    def draw(self, surf):
        surf.fill(BG_COLOR)
        # draw edges
        total_cross, involved = count_crossings(self.nodes, self.edges)
        edge_cross_set = involved
        for i, (u, v) in enumerate(self.edges):
            a = self.nodes[u]['pos']; b = self.nodes[v]['pos']
            color = EDGE_CROSS if i in edge_cross_set else EDGE_CLEAR
            width = 4 if i in edge_cross_set else 3
            pygame.draw.line(surf, color, a, b, width)

        # draw nodes
        for n in self.nodes:
            x, y = int(n['pos'][0]), int(n['pos'][1])
            pygame.draw.circle(surf, NODE_COLOR, (x,y), NODE_RADIUS)
            pygame.draw.circle(surf, NODE_BORDER, (x,y), NODE_RADIUS, 2)
            txt = FONT.render(str(n['id']), True, (20,20,20))
            tw, th = txt.get_size()
            surf.blit(txt, (x - tw//2, y - th//2))

        # draw UI panel background
        pygame.draw.rect(screen, (245,245,245), (CANVAS_W, 0, UI_W, HEIGHT))
        pygame.draw.line(screen, (220,220,220), (CANVAS_W, 0), (CANVAS_W, HEIGHT), 2)

        # draw buttons
        for b in self.buttons:
            b.draw(screen)

        # HUD
        elapsed = int(time.time() - self.start_time)
        score = calculate_score(self.moves, elapsed, self.nodes, self.edges)
        self.score = score
        text_y = 20
        def blit_label(label, val):
            nonlocal text_y
            txt = BIGFONT.render(f"{label}: {val}", True, (30,30,30))
            screen.blit(txt, (CANVAS_W + 16, text_y))
            text_y += 30
        blit_label("Crossings", total_cross)
        blit_label("Moves", self.moves)
        blit_label("Time(s)", elapsed)
        blit_label("Score", score)
        solved_txt = "Planar ✓" if total_cross == 0 else "Not planar"
        screen.blit(BIGFONT.render(solved_txt, True, (0,0,0)), (CANVAS_W + 16, text_y))
        # tip
        tip = "Drag nodes to remove crossings. Red edges cross, green edges are clear."
        screen.blit(FONT.render(tip, True, (90,90,90)), (CANVAS_W + 12, HEIGHT - 28))

    def handle_mouse_down(self, pos):
        # check UI buttons
        for b in self.buttons:
            if b.is_hover(pos):
                # dispatch by identity
                if b is self.btn_reset:
                    self.reset_positions()
                elif b is self.btn_k5:
                    self.generate_k5()
                elif b is self.btn_k33:
                    self.generate_k33()
                elif b is self.btn_rand:
                    self.generate_random()
                elif b is self.btn_hint:
                    self.ai_hint()
                elif b is self.btn_auto:
                    self.ai_start()
                elif b is self.btn_stop:
                    self.ai_stop()
                return

        # if click inside canvas, check nodes for dragging
        if pos[0] <= CANVAS_W:
            for n in reversed(self.nodes):  # reversed -> topmost first (not layered but OK)
                x, y = n['pos']
                if math.hypot(pos[0]-x, pos[1]-y) <= NODE_RADIUS + 2:
                    self.dragging = n['id']
                    self.drag_offset = (x - pos[0], y - pos[1])
                    return

    def handle_mouse_up(self, pos):
        if self.dragging is not None:
            self.moves += 1
        self.dragging = None

    def handle_mouse_motion(self, pos):
        if self.dragging is not None:
            # find node object by id
            n = next((x for x in self.nodes if x['id'] == self.dragging), None)
            if n is None: return
            newx = pos[0] + self.drag_offset[0]
            newy = pos[1] + self.drag_offset[1]
            # clamp to canvas
            newx = max(NODE_RADIUS+4, min(CANVAS_W - NODE_RADIUS - 4, newx))
            newy = max(NODE_RADIUS+4, min(CANVAS_H - NODE_RADIUS - 4, newy))
            n['pos'][0] = newx
            n['pos'][1] = newy

# ---------- Run the game ----------
def main():
    clock = pygame.time.Clock()
    game = PlanarityGame()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.MOUSEBUTTONDOWN:
                if ev.button == 1:
                    game.handle_mouse_down(ev.pos)
            elif ev.type == pygame.MOUSEBUTTONUP:
                if ev.button == 1:
                    game.handle_mouse_up(ev.pos)
            elif ev.type == pygame.MOUSEMOTION:
                game.handle_mouse_motion(ev.pos)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_r:
                    game.reset_positions()
                elif ev.key == pygame.K_1:
                    game.generate_k5()
                elif ev.key == pygame.K_2:
                    game.generate_k33()
                elif ev.key == pygame.K_3:
                    game.generate_random()
                elif ev.key == pygame.K_SPACE:
                    if game.solver.running:
                        game.ai_stop()
                    else:
                        game.ai_start()

        game.update(dt)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
