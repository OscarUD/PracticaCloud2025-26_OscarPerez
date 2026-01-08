"""
show_resources.py
Muestra los recursos AWS almacenados en el archivo shelve.
Útil para verificar qué se ha creado.
"""
import shelve

def main():
    print("\nRecursos AWS almacenados en aws_resources.db:\n")
    
    try:
        with shelve.open("aws_resources.db", flag="r") as db:
            if not db.keys():
                print("   (vacío - no hay recursos)")
                return
            
            for key in sorted(db.keys()):
                value = db[key]
                # Truncar valores muy largos
                if len(str(value)) > 80:
                    display_value = str(value)[:77] + "..."
                else:
                    display_value = value
                print(f"   {key}: {display_value}")
            
            print(f"\n   Total: {len(db.keys())} recursos")
            
            # Mostrar URLs importantes
            print("\nURLs importantes:")
            if "website-url" in db:
                print(f"   Dashboard: {db['website-url']}")
            if "api-gateway-endpoint" in db:
                print(f"   API: {db['api-gateway-endpoint']}/items")
            if "uploads-bucket" in db:
                print(f"   Upload CSV: aws s3 cp archivo.csv s3://{db['uploads-bucket']}/")
                
    except FileNotFoundError:
        print("   No se encontró aws_resources.db")
        print("   Ejecuta primero: python infra/deploy_all.py")
    except Exception as e:
        print(f"   Error: {e}")

if __name__ == "__main__":
    main()
