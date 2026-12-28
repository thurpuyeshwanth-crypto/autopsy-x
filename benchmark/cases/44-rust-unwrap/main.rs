fn port(args: &[String]) -> u16 {
    args.get(1).unwrap().parse().unwrap()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    println!("{}", port(&args));
}
