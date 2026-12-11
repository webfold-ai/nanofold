//! Token counts on the house basis: the vocabulary is learned from the
//! original's source (the training file), and the target text is counted
//! under that vocabulary. Training is deterministic hash-table counting,
//! so freeze and check derive the same vocabulary from the same training
//! file - the rewrite is measured in the original's units.
//!
//! Usage: webfold-tokencount <training-file> <count-file>

use std::fs;
use std::process::exit;
use tokenizer::Tokenizer;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: webfold-tokencount <training-file> <count-file>");
        exit(2);
    }
    let training = fs::read_to_string(&args[1]).unwrap_or_else(|e| {
        eprintln!("webfold-tokencount: cannot read training file: {}", e);
        exit(2);
    });
    let target = fs::read_to_string(&args[2]).unwrap_or_else(|e| {
        eprintln!("webfold-tokencount: cannot read count file: {}", e);
        exit(2);
    });
    let mut tok = Tokenizer::new(3);
    tok.train(&training);
    let ids = tok.encode(&target);
    println!("{}", ids.len());
}
