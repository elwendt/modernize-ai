from ast import Delete
from itertools import product
from os import name
from functools import partial
from re import M
import tkinter as tk
import sqlite3
import math
from contextlib import closing
from tkinter import messagebox, ttk
from pathlib import Path

# Create global references
main_window = None

# declare constants, facts about the program that must remain constant throughout
CATEGORIES = ["Food", "Beverages",  "Cleaning Supplies"]

DB_PATH = Path(__file__).resolve().with_name("inventory.db")


def initialize_database():
	"""Create the Products table if it doesn't exist."""
	with closing(sqlite3.connect(DB_PATH)) as conn:
		with conn:
			c = conn.cursor()
			c.execute("""
				CREATE TABLE IF NOT EXISTS Products (
					ProductID INTEGER PRIMARY KEY AUTOINCREMENT,
					ProductName TEXT NOT NULL,
					Category TEXT NOT NULL,
					Price REAL NOT NULL CHECK (Price >= 0),
					Quantity INTEGER NOT NULL CHECK (Quantity >= 0)
				)
			""")

# Function to search data in SQLite database
def search_product(entry_search):
	product_id_text = entry_search.get().strip()

	if not product_id_text:
			messagebox.showerror("Input Error", "Please enter a Product ID to search.")
			return

	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			product = conn.execute(
				"""SELECT ProductID, ProductName, Category, Price, Quantity 
				FROM Products
				WHERE ProductID = ?
				""",
				(product_id_text,),
			).fetchone()
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	if product is None:
		messagebox.showinfo(
			"Not Found", f"Product ID {product_id_text} not found in the database."
			)
		return

	found_id, name, category, price, quantity = product
	messagebox.showinfo(
		"Product Found",
		f"Product ID: {found_id}\n"
		f"Name: {name}\n"
		f"Category: {category}\n"
		f"Price: {price}\n"
		f"Quantity: {quantity}"
	)

# Function to insert data into SQLite database
def insert_data(entry_product_name, entry_category, entry_price, entry_quantity):
	ProductID = None # This will be auto-incremented by the database
	ProductName = entry_product_name.get().strip()
	Category = entry_category.get().strip()
	Price = entry_price.get().strip()
	Quantity = entry_quantity.get().strip()

	if not ProductName or not Category or not Price or not Quantity:
		messagebox.showerror("Input Error", "Please fill in all fields.")
		return

	try:
		Price = float(Price)
		Quantity = int(Quantity)
	except ValueError:
		messagebox.showerror("Input Error", "Please enter valid numeric values.")
		return

	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			with conn:
				c = conn.cursor()

				c.execute("""
					INSERT INTO Products (ProductName, Category, Price, Quantity)
					VALUES (?, ?, ?, ?)
					""", 
					(ProductName, Category, Price, Quantity))
				messagebox.showinfo("Success", "Data inserted successfully!")
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	for entry in (
		entry_product_name, entry_category, entry_price, entry_quantity
	):
		entry.delete(0, tk.END)

	entry_category.set('')  # Clear the combobox selection
	entry_product_name.focus_set()

	messagebox.showinfo(
		"Success",
		f"Product ID {c.lastrowid} was saved to =:\n{DB_PATH.resolve()}"
		)


def update_product(entry_search, entry_price, entry_quantity):
	try:
		product_id = int(entry_search.get().strip())
		if not 1 <= product_id <= 9999:
			raise ValueError
	except ValueError:
		messagebox.showerror("Input Error", "Please enter a valid Product ID.")
		return

	price_text = entry_price.get().strip()
	quantity_text = entry_quantity.get().strip()

	if not price_text and not quantity_text:
		messagebox.showerror(
			"Input Error", 
			"Please enter a new price, quantity, or both."
			)
		return

	try:
		price = float(price_text) if price_text else None
		quantity = int(quantity_text) if quantity_text else None

		if price is not None and (not math.isfinite(price) or price < 0):
			raise ValueError
	   
		if quantity is not None and not 0 <= quantity <= 9999:
			raise ValueError
	except ValueError:
		messagebox.showerror(
			"Input Error", 
			"Please enter valid numeric values.")
		return

	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			with conn:
				cursor = conn.execute(
					"""
					UPDATE Products
				    SET Price = COALESCE(?, Price), 
						Quantity = COALESCE(?, Quantity) 
					WHERE ProductID = ?
					""", 
					(price, quantity, product_id),
				)
				updated_count = cursor.rowcount
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	if updated_count == 0:
		messagebox.showinfo(
			"Not Found", f"Product ID {product_id} not found in the database."
			)
		return

	messagebox.showinfo(
		"Product Updated", 
		f"Product ID {product_id} was updated successfully."
		)

def delete_product(entry_search):
	try:
		product_id = int(entry_search.get().strip())
		if not 1 <= product_id <= 9999:
			raise ValueError
	except ValueError:
		messagebox.showerror("Input Error", "Please enter a valid Product ID.")
		return

	confirmed = messagebox.askyesno(
		"Confirm Delete", 
		f"Are you sure you want to delete Product ID {product_id}?"
		)
	if not confirmed:
		return

	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			with conn:
				cursor = conn.execute(
					"DELETE FROM Products WHERE ProductID = ?", 
					(product_id,),
				)
				deleted_count = cursor.rowcount
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	if deleted_count == 0:
		messagebox.showinfo(
			"Not Found", f"Product ID {product_id} not found in the database."
			)
		return

	entry_search.delete(0, tk.END)
	messagebox.showinfo(
		"Success", f"Product ID {product_id} was deleted successfully."
		)

def display_products():
	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			products = conn.execute("""
				SELECT ProductID, ProductName, Category, Price, Quantity
				FROM Products
				ORDER BY ProductID
			""").fetchall()
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	if not products:
		messagebox.showinfo("No Products", "No products found in the database.")
		return

	results_window = tk.Toplevel(main_window)
	results_window.title("All Products")
	results_window.geometry("640x300")

	columns = ("ProductID", "ProductName", "Category", "Price", "Quantity")
	table =  ttk.Treeview(results_window, columns=columns, show="headings")
	
	for column, heading, width in (
		("ProductID", "Product ID", 80),
		("ProductName", "Product Name", 200),
		("Category", "Category", 150),
		("Price", "Price", 80),
		("Quantity", "Quantity", 80)
	):
		table.heading(column, text=heading)
		table.column(column, width=width, anchor=tk.CENTER)

	scrollbar = ttk.Scrollbar(
		results_window, orient=tk.VERTICAL, command=table.yview
	)
	table.configure(yscrollcommand=scrollbar.set)

	scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
	table.pack(expand=True, fill=tk.BOTH)

	for product_id, name, category, price, quantity in products:
		table.insert(
			"", 
			tk.END, 
			values=(product_id, name, category, price, quantity)
		)


def display_inventory_value():
	try:
		with closing(sqlite3.connect(DB_PATH)) as conn:
			total_value = conn.execute("""
				SELECT COALESCE(SUM(Price * Quantity), 0) 
				FROM Products
			""").fetchone()[0]
	except sqlite3.Error as error:
		messagebox.showerror("Database Error", str(error))
		return

	messagebox.showinfo(
		"Total Inventory Value",
		f"Total inventory value: ${total_value:.2f}"
	)

def create_widget():
	global main_window

	main_window = tk.Tk()
	main_window.title("Inventory Management System")
	main_window.geometry("300x450")
	main_window.columnconfigure(0, weight=1)
	main_window.columnconfigure(1, weight=1)
	main_window.minsize(300, 450)

	heading = tk.Label(
		main_window, 
		text="Inventory Management System", 
		font=("Segoe UI", 12, "bold"),
		anchor="center"
	)
	heading.grid(
		row=0, column=0, columnspan=2, 
		padx=10, pady=(12, 8), sticky="ew"
	)

	# Create labels and entry fields for product information
	label_search = tk.Label(main_window, text=" Search by Product ID:")
	label_search.grid(row=1, column=0, sticky=tk.W, padx=(10, 5), pady=10)
	entry_search = tk.Entry(main_window)
	entry_search.grid(row=1, column=1)

	label_name = tk.Label(main_window, text="Product Name:")
	label_name.grid(row=2, column=0, sticky=tk.W, padx=(10, 5), pady=10)
	entry_product_name = tk.Entry(main_window)
	entry_product_name.grid(row=2, column=1)

	label_category = tk.Label(main_window, text="Category:")
	label_category.grid(row=3, column=0, sticky=tk.W, padx=(10, 5), pady=10)
	entry_category = ttk.Combobox(main_window, values=CATEGORIES, state="readonly", width=17)
	entry_category.grid(row=3, column=1)

	label_price = tk.Label(main_window, text="Price:")
	label_price.grid(row=4, column=0, sticky=tk.W, padx=(10, 5), pady=10)
	entry_price = tk.Entry(main_window)
	entry_price.grid(row=4, column=1)

	label_quantity = tk.Label(main_window, text="Quantity:")
	label_quantity.grid(row=5, column=0, sticky=tk.W, padx=(10, 5), pady=10)
	entry_quantity = tk.Entry(main_window)
	entry_quantity.grid(row=5, column=1)

	# Saves a reference to the widget
	search_command = partial(search_product, entry_search)

	insert_command = partial(insert_data, 
						  entry_product_name, 
						  entry_category, 
						  entry_price, 
						  entry_quantity
						  )

	# Create a button to search the database
	button_search = tk.Button(main_window, text="Search", command=search_command)
	button_search.grid(row=6, column=0, padx=8, pady=10, sticky="ew")

	# Create a button to submit the data
	button_insert = tk.Button(main_window, text="Insert Data", command=insert_command)
	button_insert.grid(row=6, column=1, padx=8, pady=10, sticky="ew")

	# Create a button to display all products
	button_display = tk.Button(main_window, text="Display All Products", command=display_products)
	button_display.grid(row=7, column=0, padx=8, pady=10, sticky="ew")

	# Create a button to display the total inventory value
	button_inventory_value = tk.Button(main_window, text="Display Inventory Value", command=display_inventory_value)
	button_inventory_value.grid(row=7, column=1, padx=8, pady=10, sticky="ew")

	# Create a button to update a product
	button_update = tk.Button(main_window, text="Update Product", command=partial(update_product, entry_search, entry_price, entry_quantity))
	button_update.grid(row=8, column=0, padx=8, pady=10, sticky="ew")

	# Create a button to delete a product
	button_delete = tk.Button(main_window, text="Delete Product", command=partial(delete_product, entry_search))
	button_delete.grid(row=8, column=1, padx=8, pady=10, sticky="ew")

	# Create Exit button
	button_exit = tk.Button(main_window, text="Exit", command=main_window.quit)
	button_exit.grid(row=9, column=0, columnspan=2, padx=8, pady=10, sticky="ew")

	# Create Menu Bar
	menu_bar = tk.Menu(main_window)

	file_menu = tk.Menu(menu_bar, tearoff=False)
	file_menu.add_command(label="Exit", command=main_window.quit)

	menu_bar.add_cascade(label="File", menu=file_menu)

	products_menu = tk.Menu(menu_bar, tearoff=False)
	products_menu.add_command(label="Search Product", command=search_command)
	products_menu.add_separator()
	products_menu.add_command(label="Insert Product", command=insert_command)
	products_menu.add_command(label="Update Product", command=partial(update_product, entry_search, entry_price, entry_quantity))
	products_menu.add_command(label="Delete Product", command=partial(delete_product, entry_search))
	products_menu.add_separator()
	products_menu.add_command(label="Display All Products", command=display_products)
	products_menu.add_command(label="Display Inventory Value", command=display_inventory_value)

	menu_bar.add_cascade(label="Products", menu=products_menu)

	main_window.config(menu=menu_bar)

# Start the tkinter main loop
def main():
	initialize_database()
	create_widget()
	main_window.mainloop()


if __name__ == "__main__":
    main()

