#%%
from pathlib import Path
from PIL import Image

BASE_DIR = Path(".")
OUT_DIR = BASE_DIR / "output"
OUT_DIR.mkdir(exist_ok=True)

# 底板：檔名 + 輸出字尾
boards = {
    "Board_1.png": "",    # 產生 M1.png
    "Board_2.png": "G",   # 產生 M1G.png
}

symbols = ["C1"] + [f"M{i}" for i in range(1, 9)] + ["WW", "WW1"]

# 每個符號自己的縮放比例
SCALE_MAP = {
    "C1": 0.6,
    "M1": 1.0,
    "M2": 1.0,
    "M3": 1.0,
    "M4": 1.0,
    "M5": 1.0,
    "M6": 1.0,
    "M7": 1.0,
    "M8": 1.0,
    "WW": 0.7,
    "WW1": 0.7,
}

def ensure_rgba(img):
    return img.convert("RGBA") if img.mode != "RGBA" else img

def main():
    for board_file, suffix in boards.items():
        board = ensure_rgba(Image.open(BASE_DIR / board_file))
        bw, bh = board.size

        for sym in symbols:
            scale = SCALE_MAP.get(sym, 0.6)

            # 只讀一份原始符號圖：M1.png
            symbol = ensure_rgba(Image.open(BASE_DIR / f"{sym}.png"))
            sw, sh = symbol.size

            new_w = int(sw * scale)
            new_h = int(sh * scale)
            symbol_resized = symbol.resize((new_w, new_h), Image.LANCZOS)

            x = (bw - new_w) // 2
            y = (bh - new_h) // 2

            out = board.copy()
            out.alpha_composite(symbol_resized, (x, y))

            # 輸出成 M1.png / M1G.png
            out_name = f"{sym}{suffix}.png"
            out_path = OUT_DIR / out_name
            out.save(out_path)
            print("Saved:", out_path)

if __name__ == "__main__":
    main()

# %%
import cv2
from PIL import Image
import numpy as np

# 全域變數存儲選取區域
rect_start = None
rect_end = None
drawing = False
selected_region = None

def select_region(event, x, y, flags, param):
    """滑鼠回調函數用於選取區域"""
    global rect_start, rect_end, drawing, selected_region
    
    if event == cv2.EVENT_LBUTTONDOWN:
        drawing = True
        rect_start = (x, y)
        rect_end = (x, y)
    
    elif event == cv2.EVENT_MOUSEMOVE:
        if drawing:
            rect_end = (x, y)
    
    elif event == cv2.EVENT_LBUTTONUP:
        drawing = False
        rect_end = (x, y)
        # 確保座標是從左上到右下
        x1 = min(rect_start[0], rect_end[0])
        y1 = min(rect_start[1], rect_end[1])
        x2 = max(rect_start[0], rect_end[0])
        y2 = max(rect_start[1], rect_end[1])
        selected_region = (x1, y1, x2, y2)

def create_gif_from_video():
    """從影片生成GIF"""
    # 設定輸出目錄
    from pathlib import Path
    output_dir = Path(".") / "output"
    output_dir.mkdir(exist_ok=True)
    
    # 輸入參數
    video_path = input("請輸入影片路徑: ").strip('"')
    start_sec = float(input("請輸入開始秒數: "))
    end_sec = float(input("請輸入結束秒數: "))
    
    # 開啟影片
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print("無法開啟影片！")
        return
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    
    # 跳到開始時間
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(start_sec * fps))
    
    # 讀取第一幀用於選取區域
    ret, first_frame = cap.read()
    if not ret:
        print("無法讀取影片幀！")
        cap.release()
        return
    
    # 顯示第一幀讓使用者選取區域
    global rect_start, rect_end, drawing, selected_region
    selected_region = None
    
    cv2.namedWindow("選取區域 - 按ESC確認")
    cv2.setMouseCallback("選取區域 - 按ESC確認", select_region)
    
    print("請用滑鼠拖曳選取要轉成GIF的區域，然後按ESC鍵確認")
    
    while True:
        display_frame = first_frame.copy()
        
        # 繪製選取框
        if rect_start and rect_end:
            cv2.rectangle(display_frame, rect_start, rect_end, (0, 255, 0), 2)
        
        cv2.imshow("選取區域 - 按ESC確認", display_frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == 27:  # ESC鍵
            break
    
    cv2.destroyAllWindows()
    
    if selected_region is None:
        print("未選取區域！")
        cap.release()
        return
    
    x1, y1, x2, y2 = selected_region
    print(f"選取區域: ({x1}, {y1}) 到 ({x2}, {y2})")
    
    # 重新定位到開始時間
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(start_sec * fps))
    
    # 收集幀
    frames = []
    frame_count = 0
    max_frames = int((end_sec - start_sec) * fps)
    
    print("正在處理影片...")
    
    while frame_count < max_frames:
        ret, frame = cap.read()
        if not ret:
            break
        
        # 裁切選取的區域
        cropped = frame[y1:y2, x1:x2]
        
        # 轉換BGR到RGB
        rgb_frame = cv2.cvtColor(cropped, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(rgb_frame)
        frames.append(pil_image)
        
        frame_count += 1
    
    cap.release()
    
    if not frames:
        print("沒有幀可以處理！")
        return
    
    # 儲存GIF
    output_path = output_dir / "output1.gif"
    
    # 計算每幀的持續時間（毫秒）
    duration = int(1000 / fps)
    
    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=0
    )
    
    print(f"GIF已儲存到: {output_path}")
    print(f"共 {len(frames)} 幀")

if __name__ == "__main__":
    create_gif_from_video()

# %%
