from flask import Flask, render_template, request, redirect, url_for
import json
import os
from datetime import datetime, date

app = Flask(__name__)

RUTA_PRODUCTOS = 'productos.json'
RUTA_FACTURAS = 'facturas.json'
RUTA_CIERRES = 'cierres.json'

# ------------------------ Funciones de Archivo ------------------------

def cargar_productos():
    if os.path.exists(RUTA_PRODUCTOS):
        with open(RUTA_PRODUCTOS, 'r') as f:
            return json.load(f)
    return []

def guardar_productos(productos):
    with open(RUTA_PRODUCTOS, 'w') as f:
        json.dump(productos, f, indent=4)

def cargar_facturas():
    if os.path.exists(RUTA_FACTURAS):
        with open(RUTA_FACTURAS, 'r') as f:
            return json.load(f)
    return []

def guardar_facturas(facturas):
    with open(RUTA_FACTURAS, 'w') as f:
        json.dump(facturas, f, indent=4)

def obtener_siguiente_numero_ticket():
    facturas = cargar_facturas()
    if facturas:
        return max(f['numero'] for f in facturas) + 1
    return 1

def guardar_cierre_diario(cierre):
    cierres = []
    if os.path.exists(RUTA_CIERRES):
        with open(RUTA_CIERRES, 'r') as f:
            cierres = json.load(f)
    cierres.append(cierre)
    with open(RUTA_CIERRES, 'w') as f:
        json.dump(cierres, f, indent=4)

# ------------------------ Rutas ------------------------

@app.route('/')
def index():
    hoy = date.today().strftime('%Y-%m-%d')
    facturas = cargar_facturas()
    total_hoy = sum(f['total'] for f in facturas if f['fecha'].startswith(hoy))
    return render_template('index.html', total_hoy=round(total_hoy, 2))

@app.route('/guardar_resumen_dia', methods=['POST'])
def guardar_resumen_dia():
    efectivo = float(request.form['efectivo'])
    transferencia = float(request.form['transferencia'])
    debito = float(request.form['debito'])
    total = efectivo + transferencia + debito

    resumen = (
        f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Total Facturado: ${total}\n"
        f"Pago en Efectivo: ${efectivo}\n"
        f"Pago por Transferencia: ${transferencia}\n"
        f"Pago por Débito: ${debito}\n"
        f"{'-'*40}\n"
    )

    nombre_archivo = f"resumen_dia_{date.today()}.txt"
    with open(nombre_archivo, 'w', encoding='utf-8') as f:
        f.write(resumen)

    guardar_cierre_diario({
        'fecha': datetime.now().strftime('%Y-%m-%d'),
        'efectivo': efectivo,
        'transferencia': transferencia,
        'debito': debito,
        'total': total
    })

    return redirect(url_for('index'))

@app.route('/resetear_dia', methods=['POST'])
def resetear_dia():
    guardar_facturas([])
    return redirect(url_for('index'))

@app.route('/productos', methods=['GET', 'POST'])
def ver_productos():
    productos = cargar_productos()
    search_query = request.args.get('search', '')
    if search_query:
        productos = [p for p in productos if search_query.lower() in p['name'].lower() or search_query.lower() in p['key'].lower()]
    return render_template('productos.html', products=productos)

@app.route('/agregar', methods=['POST'])
def agregar():
    productos = cargar_productos()
    key = request.form['key']
    name = request.form['name']
    price = float(request.form['price'])
    stock = int(request.form['stock'])

    for producto in productos:
        if producto['key'] == key:
            producto['stock'] += stock
            guardar_productos(productos)
            return redirect(url_for('index'))

    nuevo = {'key': key, 'name': name, 'price': price, 'stock': stock}
    productos.append(nuevo)
    guardar_productos(productos)
    return redirect(url_for('index'))

@app.route('/generar_ticket', methods=['POST'])
def generar_ticket():
    productos = cargar_productos()
    facturas = cargar_facturas()

    productos_seleccionados = request.form.getlist('productos[]')
    selected_products = []
    total_factura = 0

    for producto_json in productos_seleccionados:
        producto = json.loads(producto_json)
        nombre = producto.get('nombre', '')
        cantidad = producto.get('cantidad', 0)
        precio = producto.get('precio', 0)
        key = producto.get('clave', '')

        if isinstance(precio, (int, float)) and isinstance(cantidad, int) and cantidad > 0:
            subtotal = cantidad * precio
            total_factura += subtotal

            selected_products.append({
                'key': key,
                'name': nombre,
                'price': precio,
                'quantity': cantidad,
                'total': round(subtotal, 2)
            })

            for prod in productos:
                if prod['key'] == key:
                    prod['stock'] -= cantidad
                    if prod['stock'] < 0:
                        prod['stock'] = 0
                    break

    guardar_productos(productos)

    numero_ticket = obtener_siguiente_numero_ticket()
    fecha = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    nueva_factura = {
        'numero': numero_ticket,
        'fecha': fecha,
        'productos': selected_products,
        'total': round(total_factura, 2)
    }

    facturas.append(nueva_factura)
    guardar_facturas(facturas)

    return render_template(
        'ticket.html',
        selected_products=selected_products,
        total_factura=round(total_factura, 2),
        numero_ticket=numero_ticket,
        fecha=fecha
    )

@app.route('/historial')
def historial():
    facturas = cargar_facturas()
    return render_template('historial.html', facturas=facturas)

@app.route('/reset_productos', methods=['POST'])
def reset_productos():
    productos_predeterminados = [
        {"key": "A001", "name": "Producto A", "price": 10.00, "stock": 100},
        {"key": "A002", "name": "Producto B", "price": 20.00, "stock": 150},
        {"key": "A003", "name": "Producto C", "price": 30.00, "stock": 200}
    ]
    guardar_productos(productos_predeterminados)
    return redirect(url_for('ver_productos'))

@app.route('/exportar_historial')
def exportar_historial():
    facturas = cargar_facturas()
    nombre_archivo = 'historial_facturas.txt'

    with open(nombre_archivo, 'w', encoding='utf-8') as f:
        for factura in facturas:
            f.write(f"Ticket N° {factura['numero']}\n")
            f.write(f"Fecha: {factura['fecha']}\n")
            f.write("Productos:\n")
            for prod in factura['productos']:
                f.write(f"  - {prod['name']} | Cantidad: {prod['quantity']} | Precio: ${prod['price']} | Total: ${prod['total']}\n")
            f.write(f"Total Factura: ${factura['total']}\n")
            f.write("-" * 40 + "\n\n")

    return f"Historial exportado a {nombre_archivo}"

if __name__ == '__main__':
    app.run(debug=True)
