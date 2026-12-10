//! Tiny safe crate for the rust-nanolizer round-trip: three public functions,
//! no unsafe, no dependencies.

pub fn rotate_left3(x: u64, k: u32) -> u64 {
    x.rotate_left(k % 64)
}

pub fn count_ones(x: u64) -> u32 {
    x.count_ones()
}

pub fn clamp_add(a: u64, b: u64, max: u64) -> u64 {
    a.saturating_add(b).min(max)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rotate_wraps() {
        assert_eq!(rotate_left3(1, 65), 2);
    }

    #[test]
    fn clamp_saturates() {
        assert_eq!(clamp_add(u64::MAX, 5, 100), 100);
    }
}
