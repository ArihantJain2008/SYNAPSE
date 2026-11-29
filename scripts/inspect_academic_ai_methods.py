import inspect
import importlib

MODULES = [
    "services.gmail_academic_processing_service",
    "services.academic_email_classifier",
    "services.academic_email_extractor",
]

print("=" * 70)
print("ACADEMIC AI - ACTUAL IMPLEMENTATION INSPECTION")
print("=" * 70)

for module_name in MODULES:
    print(f"\n{'=' * 70}")
    print(f"MODULE: {module_name}")
    print("=" * 70)

    try:
        module = importlib.import_module(module_name)
    except Exception as e:
        print(f"Import failed: {type(e).__name__}: {e}")
        continue

    print("\nClasses:")
    classes = [
        (name, obj)
        for name, obj in inspect.getmembers(module, inspect.isclass)
        if obj.__module__ == module_name
    ]

    for name, cls in classes:
        print(f"\nCLASS: {name}")
        try:
            print(f"Constructor: {inspect.signature(cls)}")
        except Exception:
            pass

        methods = [
            (method_name, method)
            for method_name, method in inspect.getmembers(cls, inspect.isfunction)
            if not method_name.startswith("_")
        ]

        for method_name, method in methods:
            try:
                print(f"\n--- {name}.{method_name}{inspect.signature(method)} ---")
                print(inspect.getsource(method))
            except Exception as e:
                print(f"Source unavailable: {e}")

    print("\nModule-level functions:")
    functions = [
        (name, obj)
        for name, obj in inspect.getmembers(module, inspect.isfunction)
        if obj.__module__ == module_name
    ]

    for name, function in functions:
        try:
            print(f"\n--- {name}{inspect.signature(function)} ---")
            print(inspect.getsource(function))
        except Exception as e:
            print(f"Source unavailable: {e}")

print("\nInspection complete. No Gmail, database, or task changes made.")
