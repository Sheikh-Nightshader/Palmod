import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

BYTES_PER_COLOR = 2
COLS = 16
CELL_SIZE = 25
ROWS_VISIBLE = 16
ENTRY_WIDTH = 4
FONT = ("Consolas", 9)

def rgb555_to_rgb888(value):
    r = (value >> 10) & 0x1F
    g = (value >> 5) & 0x1F
    b = value & 0x1F
    return (r << 3, g << 3, b << 3)

def rgb5551_to_rgb888(value):
    r = (value >> 11) & 0x1F
    g = (value >> 6) & 0x1F
    b = (value >> 1) & 0x1F
    return (r << 3, g << 3, b << 3)

class PaletteEditor:
    def __init__(self, root):
        self.root = root
        self.root.title("N64/Arcade Palette Editor")
        self.top_frame = tk.Frame(root)
        self.top_frame.pack(side='top', fill='both', expand=True)
        self.canvas = tk.Canvas(self.top_frame, bg='black', width=COLS*CELL_SIZE, height=ROWS_VISIBLE*CELL_SIZE)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas_scroll = tk.Scrollbar(self.top_frame, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.canvas_scroll.set)
        self.canvas_scroll.pack(side='left', fill='y')
        self.hex_frame_container = tk.Frame(root)
        self.hex_frame_container.pack(side='bottom', fill='both', expand=True)
        self.hex_canvas = tk.Canvas(self.hex_frame_container)
        self.hex_scroll = tk.Scrollbar(self.hex_frame_container, orient='vertical', command=self.hex_canvas.yview)
        self.hex_canvas.configure(yscrollcommand=self.hex_scroll.set)
        self.hex_scroll.pack(side='right', fill='y')
        self.hex_canvas.pack(side='left', fill='both', expand=True)
        self.hex_frame = tk.Frame(self.hex_canvas)
        self.hex_canvas.create_window((0,0), window=self.hex_frame, anchor='nw')
        self.hex_frame.bind("<Configure>", lambda e: self.hex_canvas.configure(scrollregion=self.hex_canvas.bbox("all")))
        self.colors = []
        self.hex_entries = []
        self.offset_labels = []
        self.color_rects = []
        self.rom_data = bytearray()
        self.rom_file = None
        self.offset = 0
        self.format = tk.StringVar(value='RGB555')
        self.endian = tk.StringVar(value='big')
        self.selected_idx = None
        self.build_ui()

    def build_ui(self):
        menubar = tk.Menu(self.root)
        filemenu = tk.Menu(menubar, tearoff=0)
        filemenu.add_command(label="Open ROM", command=self.load_rom)
        filemenu.add_command(label="Save ROM", command=self.save_rom)
        filemenu.add_command(label="Jump to Offset", command=self.jump_offset)
        filemenu.add_command(label="Search Hex", command=self.search_hex)
        menubar.add_cascade(label="File", menu=filemenu)
        formatmenu = tk.Menu(menubar, tearoff=0)
        formatmenu.add_radiobutton(label="RGB555", variable=self.format, value='RGB555', command=self.update_canvas)
        formatmenu.add_radiobutton(label="RGB5551", variable=self.format, value='RGB5551', command=self.update_canvas)
        menubar.add_cascade(label="Format", menu=formatmenu)
        endianmenu = tk.Menu(menubar, tearoff=0)
        endianmenu.add_radiobutton(label="Big Endian", variable=self.endian, value='big', command=self.show_palette)
        endianmenu.add_radiobutton(label="Little Endian", variable=self.endian, value='little', command=self.show_palette)
        menubar.add_cascade(label="Endian", menu=endianmenu)
        self.root.config(menu=menubar)

    def load_rom(self):
        file_path = filedialog.askopenfilename(title="Open ROM")
        if not file_path:
            return
        with open(file_path, 'rb') as f:
            self.rom_data = bytearray(f.read())
        self.rom_file = file_path
        self.offset = 0
        self.show_palette()

    def save_rom(self):
        if not self.rom_file:
            return
        for i, entry in enumerate(self.hex_entries):
            try:
                val = int(entry.get(), 16) & 0xFFFF
                raw = val
                if self.endian.get() == 'little':
                    raw = ((val & 0x00FF) << 8) | ((val & 0xFF00) >> 8)
                idx = self.offset + i*2
                self.rom_data[idx:idx+2] = raw.to_bytes(2, self.endian.get())
            except:
                continue
        with open(self.rom_file, 'wb') as f:
            f.write(self.rom_data)
        messagebox.showinfo("Saved", "ROM saved successfully!")

    def jump_offset(self):
        if not self.rom_data:
            return
        off = simpledialog.askstring("Offset", "Enter hex offset (e.g., 0x1234):")
        if off:
            try:
                self.offset = int(off, 16)
                self.show_palette()
            except:
                messagebox.showerror("Error", "Invalid offset")

    def search_hex(self):
        if not self.rom_data:
            return
        val = simpledialog.askstring("Search", "Enter hex value to find (2 bytes, e.g., 7FFF):")
        if val:
            try:
                val_int = int(val, 16)
                raw = val_int
                if self.endian.get() == 'little':
                    raw = ((val_int & 0x00FF) << 8) | ((val_int & 0xFF00) >> 8)
                idx = self.rom_data.find(raw.to_bytes(2, self.endian.get()))
                if idx != -1:
                    self.offset = idx
                    self.show_palette()
                    messagebox.showinfo("Found", f"Value found at 0x{idx:06X}")
                else:
                    messagebox.showinfo("Not Found", "Value not found in ROM")
            except:
                messagebox.showerror("Error", "Invalid hex value")

    def show_palette(self):
        self.canvas.delete("all")
        for widget in self.hex_frame.winfo_children():
            widget.destroy()
        self.colors.clear()
        self.hex_entries.clear()
        self.offset_labels.clear()
        self.color_rects.clear()
        self.selected_idx = None
        start = self.offset
        data = self.rom_data
        num_colors = min(ROWS_VISIBLE*COLS, (len(data)-start)//2)
        for i in range(num_colors):
            idx = start + i*2
            val = int.from_bytes(data[idx:idx+2], self.endian.get())
            if self.endian.get() == 'little':
                val = ((val & 0x00FF) << 8) | ((val & 0xFF00) >> 8)
            self.colors.append(val)
        for row in range(ROWS_VISIBLE):
            offset_label = tk.Label(self.hex_frame, text=f"{self.offset + row*COLS*2:06X}", width=6, bg='grey', fg='white')
            offset_label.grid(row=row, column=0, sticky='w')
            self.offset_labels.append(offset_label)
            for col in range(COLS):
                i = row*COLS + col
                if i >= len(self.colors):
                    break
                val = self.colors[i]
                r, g, b = rgb555_to_rgb888(val) if self.format.get()=='RGB555' else rgb5551_to_rgb888(val)
                x, y = col*CELL_SIZE, row*CELL_SIZE
                rect = self.canvas.create_rectangle(x, y, x+CELL_SIZE, y+CELL_SIZE, fill=f'#{r:02x}{g:02x}{b:02x}', outline='white')
                self.canvas.tag_bind(rect, "<Button-1>", lambda e, idx=i: self.select_color(idx))
                self.color_rects.append(rect)
                entry = tk.Entry(self.hex_frame, width=ENTRY_WIDTH, font=FONT)
                entry.grid(row=row, column=col+1, padx=1, pady=1)
                entry.insert(0, f'{val:04X}')
                entry.bind("<KeyRelease>", lambda e, idx=i: self.update_color(idx))
                entry.bind("<FocusIn>", lambda e, idx=i: self.select_color(idx))
                self.hex_entries.append(entry)
        self.hex_frame.update_idletasks()
        self.hex_canvas.configure(scrollregion=self.hex_canvas.bbox("all"))

    def select_color(self, idx):
        if self.selected_idx is not None:
            self.hex_entries[self.selected_idx].config(bg='white')
        self.selected_idx = idx
        self.hex_entries[idx].config(bg='yellow')
        self.hex_entries[idx].focus_set()

    def update_color(self, idx):
        try:
            val = int(self.hex_entries[idx].get(), 16) & 0xFFFF
            self.colors[idx] = val
            raw = val
            if self.endian.get() == 'little':
                raw = ((val & 0x00FF) << 8) | ((val & 0xFF00) >> 8)
            r, g, b = rgb555_to_rgb888(raw) if self.format.get()=='RGB555' else rgb5551_to_rgb888(raw)
            self.canvas.itemconfig(self.color_rects[idx], fill=f'#{r:02x}{g:02x}{b:02x}')
        except:
            pass

    def update_canvas(self):
        for i, val in enumerate(self.colors):
            self.update_color(i)

root = tk.Tk()
editor = PaletteEditor(root)
root.mainloop()
