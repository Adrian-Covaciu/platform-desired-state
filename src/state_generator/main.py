from state_generator.k8s_generator import generate_service, generate_all_services

def main() -> None:
    generate_all_services()

if __name__ == "__main__":
    main()