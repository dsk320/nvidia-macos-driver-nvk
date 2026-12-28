use metal2vulkan::passes::{Stage, TransformOptions};
use metal2vulkan::{translate_sanitized_native_reflected, disassemble};
use std::collections::BTreeMap;
use std::process::{Command, Stdio};
use std::io::Write;

#[test]
fn production_descriptor_paths() {
    assert!(std::env::var_os("NVMTL_NO_TIER2_FIXED").is_none());
    assert!(std::env::var_os("NVMTL_NO_BINDLESS_ALL").is_none());
    let a = include_str!("argument_buffer_wrapped_resource.rs");
    let b = include_str!("reflection_covers_declared_bindings.rs");
    let c = include_str!("reflection_describes_the_image_it_binds.rs");
    let work = std::env::temp_dir().join(format!("dsk-rc25-{}", std::process::id()));
    std::fs::create_dir(&work).unwrap();
    for (tests, key, stage) in [
        (a, "FLAT_C_ARRAY", Stage::Fragment),
        (b, "SAMPLER_LESS_TEXTURE_READ", Stage::Kernel),
        (b, "RUNTIME_TEXTURE_ARRAY", Stage::Kernel),
        (b, "FIXED_TEXTURE_ARRAY", Stage::Kernel),
        (b, "FIXED_DEPTH_TEXTURE_ARRAY", Stage::Kernel),
        (b, "CONSTEXPR_SAMPLERS", Stage::Fragment),
        (b, "UNREAD_CONSTEXPR_SAMPLER", Stage::Fragment),
        (c, "CUBE_TEXEL_COPY", Stage::Kernel),
        (c, "TEXTURE_SHAPE_GRAMMAR", Stage::Kernel),
    ] {
        let marker = format!("const {key}: &str = r#\"");
        let ir = tests.split_once(&marker).unwrap().1.split_once("\"#;").unwrap().0;
        let (spv, info) = translate_sanitized_native_reflected(ir, stage, &work, TransformOptions::default()).unwrap();
        let mut child = Command::new(std::env::var_os("METAL2VULKAN_SPIRV_VAL").unwrap())
            .args(["--target-env","vulkan1.2","--scalar-block-layout","-"])
            .stdin(Stdio::piped()).stderr(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(&spv).unwrap();
        let output = child.wait_with_output().unwrap();
        assert!(output.status.success(),"{key} {}",String::from_utf8_lossy(&output.stderr));
        let asm = disassemble(&spv).unwrap();
        let mut sets = BTreeMap::new();
        let mut bindings = BTreeMap::new();
        for line in asm.lines() {
            match line.split_whitespace().collect::<Vec<_>>().as_slice() {
                ["OpDecorate",id,"DescriptorSet",v] => {sets.insert(*id,v.parse::<u32>().unwrap());},
                ["OpDecorate",id,"Binding",v] => {bindings.insert(*id,v.parse::<u32>().unwrap());},
                _ => {}
            }
        }
        let mut heap = vec![];
        let mut heap_ids = vec![];
        for (id, set) in sets {
            let binding = bindings[id];
            if set == 2 {
                assert!(binding<5);
                heap.push(binding);
                heap_ids.push(id);
            } else {
                assert!(info.bindings.iter().filter_map(|b|b.descriptor.as_ref())
                    .any(|d|d.set==set && d.binding==binding),"{key} {set}:{binding}");
            }
        }
        let expected = if key == "TEXTURE_SHAPE_GRAMMAR" { 3 } else { 1 };
        assert_eq!(heap, vec![0; expected], "{key}");
        if key == "FLAT_C_ARRAY" {
            let chain = asm.lines().find_map(|line| {
                let parts = line.split_whitespace().collect::<Vec<_>>();
                match parts.as_slice() {
                    [id, "=", "OpAccessChain", _, base, index] if *base == heap_ids[0] => Some((*id, *index)),
                    _ => None,
                }
            }).expect("missing heap lookup");
            assert!(!asm.contains(&format!("{} = OpConstant", chain.1)));
            assert!(asm.lines().any(|line| line.contains("OpLoad") && line.split_whitespace().last() == Some(chain.0)));
            assert!(asm.contains("OpImageSampleImplicitLod"));
        }
        println!("{key} {heap:?}");
        assert!(asm.contains("OpTypeRuntimeArray"),"{key}");
    }
    std::fs::remove_dir_all(work).unwrap();
}
