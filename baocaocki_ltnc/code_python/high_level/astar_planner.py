"""Lập bản đồ lưới chiếm dụng 2D (Occupancy Grid) và tìm đường ngắn nhất A* thuần Python.

Tương thích trực tiếp với hệ tọa độ (x, y, th) của odometry.py, dữ liệu quét (seq, x, y, sx, sy, hit)
của scanner.py và danh sách waypoints [(x, y), ...] của nav.py (Navigator).
"""
import heapq
import math


def bresenham_cells(x0, y0, x1, y1):
    """Liệt kê các ô lưới nguyên dọc theo đoạn thẳng từ (x0, y0) đến (x1, y1)."""
    cells = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = x0, y0
    while True:
        cells.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
    return cells


class OccupancyGrid2D:
    """Bản đồ lưới 2D lưu xác suất chiếm dụng dạng log-odds đơn giản (số nguyên).

    Giá trị ô > 0: vật cản; <= 0: vùng trống hoặc chưa biết.
    """

    def __init__(self, resolution_m=0.05):
        self.res = resolution_m
        self.cells = {}  # (gx, gy) -> điểm chiếm dụng [-4..+6]

    def world_to_grid(self, x_m, y_m):
        return int(round(x_m / self.res)), int(round(y_m / self.res))

    def grid_to_world(self, gx, gy):
        return round(gx * self.res, 3), round(gy * self.res, 3)

    def update_ray(self, sx, sy, ox, oy, hit=True):
        """Cập nhật một tia đo từ cảm biến (sx, sy) tới điểm cuối (ox, oy).

        - Các ô dọc tia (trừ ô cuối): giảm điểm (vùng trống).
        - Ô cuối: nếu hit=True thì tăng điểm vật cản, ngược lại đánh dấu trống.
        """
        g_start = self.world_to_grid(sx, sy)
        g_end = self.world_to_grid(ox, oy)
        ray = bresenham_cells(g_start[0], g_start[1], g_end[0], g_end[1])
        for cell in ray[:-1]:
            self.cells[cell] = max(-4, self.cells.get(cell, 0) - 1)
        if hit:
            self.cells[g_end] = min(6, self.cells.get(g_end, 0) + 2)
        else:
            self.cells[g_end] = max(-4, self.cells.get(g_end, 0) - 1)

    def update_from_scanner_points(self, points):
        """Nhận trực tiếp danh sách điểm (seq, x, y, sx, sy, hit) từ scanner.py."""
        for _, ox, oy, sx, sy, hit in points:
            self.update_ray(sx, sy, ox, oy, bool(hit))

    def obstacle_cells(self):
        return {cell for cell, score in self.cells.items() if score > 0}

    def inflated_obstacles(self, radius_m=0.16):
        """Phồng biên vật cản theo bán kính an toàn của xe để tránh va quệt."""
        rad = max(1, int(math.ceil(radius_m / self.res)))
        rad2 = rad * rad
        offsets = [(dx, dy) for dx in range(-rad, rad + 1)
                   for dy in range(-rad, rad + 1) if dx * dx + dy * dy <= rad2]
        blocked = set()
        for ox, oy in self.obstacle_cells():
            for dx, dy in offsets:
                blocked.add((ox + dx, oy + dy))
        return blocked


# 8 hướng di chuyển lân cận: (dx, dy, chi phí bước)
_NEIGHBORS_8 = (
    (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
    (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142),
)


def _line_of_sight(blocked, a, b):
    """Kiểm tra đoạn thẳng nối ô a và ô b có đi qua ô vật cản nào không."""
    for cell in bresenham_cells(a[0], a[1], b[0], b[1]):
        if cell in blocked:
            return False
    return True


def simplify_path(blocked, grid_path):
    """Rút gọn đường đi lưới thành ít điểm ngoặt nhất (Line-of-Sight pruning)."""
    if len(grid_path) <= 2:
        return list(grid_path)
    result = [grid_path[0]]
    anchor = 0
    while anchor < len(grid_path) - 1:
        furthest = anchor + 1
        for i in range(len(grid_path) - 1, anchor, -1):
            if _line_of_sight(blocked, grid_path[anchor], grid_path[i]):
                furthest = i
                break
        result.append(grid_path[furthest])
        anchor = furthest
    return result


def astar_plan(grid, start_xy, goal_xy, robot_radius_m=0.16, max_nodes=8000):
    """Tìm đường ngắn nhất từ start_xy đến goal_xy bằng thuật toán A*.

    Trả về danh sách waypoints [(x, y), ...] (đơn vị mét) hoặc None nếu không có đường.
    """
    start = grid.world_to_grid(*start_xy)
    goal = grid.world_to_grid(*goal_xy)
    blocked = grid.inflated_obstacles(robot_radius_m)
    # Cho phép xuất phát và kết thúc ngay cả khi sát mép vùng phồng biên
    blocked.discard(start)
    blocked.discard(goal)

    def heuristic(a, b):
        return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)

    open_heap = [(heuristic(start, goal), 0.0, start)]
    came_from = {}
    g_score = {start: 0.0}
    closed = set()
    expanded = 0

    while open_heap and expanded < max_nodes:
        _, g_cur, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        if current == goal:
            raw_path = [current]
            while current in came_from:
                current = came_from[current]
                raw_path.append(current)
            raw_path.reverse()
            pruned = simplify_path(blocked, raw_path)
            # Bỏ điểm xuất phát, giữ lại các waypoints cần bám (tương thích nav.py)
            return [grid.grid_to_world(gx, gy) for gx, gy in pruned[1:]]

        closed.add(current)
        expanded += 1
        cx, cy = current

        for dx, dy, step_cost in _NEIGHBORS_8:
            nxt = (cx + dx, cy + dy)
            if nxt in closed or nxt in blocked:
                continue
            # Chống cắt góc khi đi chéo qua khe giữa 2 ô vật cản
            if dx != 0 and dy != 0:
                if (cx + dx, cy) in blocked or (cx, cy + dy) in blocked:
                    continue
            tentative_g = g_cur + step_cost
            if tentative_g < g_score.get(nxt, float('inf')):
                came_from[nxt] = current
                g_score[nxt] = tentative_g
                f_score = tentative_g + heuristic(nxt, goal)
                heapq.heappush(open_heap, (f_score, tentative_g, nxt))
    return None


if __name__ == "__main__":
    # Kiểm thử nhanh: tạo bức tường chắn ngang tại y = 0,80 m (từ x = -0,30 đến +0,40 m)
    grid = OccupancyGrid2D(resolution_m=0.05)
    for step in range(-6, 9):
        ox = step * 0.05
        grid.update_ray(0.0, 0.0, ox, 0.80, hit=True)
    waypoints = astar_plan(grid, start_xy=(0.0, 1.50), goal_xy=(0.0, 0.0), robot_radius_m=0.15)
    print("So o vat can goc:", len(grid.obstacle_cells()))
    print("Lo trinh A* tu (0.0, 1.5) ve (0.0, 0.0):", waypoints)
    assert waypoints is not None and waypoints[-1] == (0.0, 0.0)
    print("KIEM THU A* THANH CONG!")
