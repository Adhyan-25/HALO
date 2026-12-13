"""Pinned Hugging Face Q4_K_M releases. Each file has a byte count and LFS SHA-256."""

MODELS = {
    'SmolLM2 135M': (
        'bartowski/SmolLM2-135M-Instruct-GGUF', '09816acd5d99df7be770d85ea30822623dab342c',
        (
            ('SmolLM2-135M-Instruct-Q4_K_M.gguf', 105454432, '2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d'),
        )),
    'Qwen3 4B': (
        'Qwen/Qwen3-4B-GGUF', 'bc640142c66e1fdd12af0bd68f40445458f3869b',
        (
            ('Qwen3-4B-Q4_K_M.gguf', 2497280256, '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5'),
        )),
    'Qwen3 8B': (
        'Qwen/Qwen3-8B-GGUF', '7c41481f57cb95916b40956ab2f0b139b296d974',
        (
            ('Qwen3-8B-Q4_K_M.gguf', 5027783488, 'd98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785'),
        )),
    'Qwen3 14B': (
        'Qwen/Qwen3-14B-GGUF', '530227a7d994db8eca5ab5ced2fb692b614357fd',
        (
            ('Qwen3-14B-Q4_K_M.gguf', 9001752960, '500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0'),
        )),
    'Qwen3 30B-A3B': (
        'Qwen/Qwen3-30B-A3B-GGUF', 'e4d4bafdfb96a411a163846265362aceb0b9c63a',
        (
            ('Qwen3-30B-A3B-Q4_K_M.gguf', 18556685824, '0d003f6662faee786ed5da3e31b29c978de5ae5d275c8794c606a7f3c01aa8f5'),
        )),
    'Qwen3 32B': (
        'Qwen/Qwen3-32B-GGUF', '938a7432affaec9157f883a87164e2646ae17555',
        (
            ('Qwen3-32B-Q4_K_M.gguf', 19762149024, 'efd971561896866f0e910cce52761ca77b1b138090c7f15fe284676d57d1f689'),
        )),
    'Qwen2.5 72B': (
        'Qwen/Qwen2.5-72B-Instruct-GGUF', '7ca3bc388f97b264c4283bc9bf1055e2abc38441',
        (
            ('qwen2.5-72b-instruct-q4_k_m-00001-of-00012.gguf', 3986869120, '3531a90691b5f4edb4bdf488246d72ce0b5d40cacfab1489718a662cec386e43'),
            ('qwen2.5-72b-instruct-q4_k_m-00002-of-00012.gguf', 3877864544, 'a4cfb079461591e2c23ef73953aeba4b2520a9b93afaa841f31adf4e480647ab'),
            ('qwen2.5-72b-instruct-q4_k_m-00003-of-00012.gguf', 3963622720, 'c67c3641d018b7ca646e7c37b50152687d4b52ce6ab6bf170b006a756b52778d'),
            ('qwen2.5-72b-instruct-q4_k_m-00004-of-00012.gguf', 3941463040, '92f5149d685ad5c5ab0fc30f5e0725d95a746d9a8e54d8397707b97dc435cd76'),
            ('qwen2.5-72b-instruct-q4_k_m-00005-of-00012.gguf', 3963688384, 'f5abb6ecd7f3ec4438a4e89ae704acd43405182a0477776d5e8aa35a71a5ecdc'),
            ('qwen2.5-72b-instruct-q4_k_m-00006-of-00012.gguf', 3941463040, 'ead67a4ac2648b0f7b71fea755f910ed208f3f8b881b55c208fc3fdca67359ee'),
            ('qwen2.5-72b-instruct-q4_k_m-00007-of-00012.gguf', 3826849152, 'f7b168a5fdf78695736a6441dc846b19251339750ea78bf993057b7bf499671d'),
            ('qwen2.5-72b-instruct-q4_k_m-00008-of-00012.gguf', 3983901792, '4ab253ada85c14097597546ac13cfb1426cb175d1d8da520b7a2904d0c323e32'),
            ('qwen2.5-72b-instruct-q4_k_m-00009-of-00012.gguf', 3921183968, '51661b80af773b488e807a03fc7ea31bb64630c50e3ee77fbb5e37bdd9ff9979'),
            ('qwen2.5-72b-instruct-q4_k_m-00010-of-00012.gguf', 3995005888, 'fcc180433606a81e2137ba1f088defe3ad51ec9353f5d129a7209614597e16f9'),
            ('qwen2.5-72b-instruct-q4_k_m-00011-of-00012.gguf', 3586683584, '57b9437649f12062bdbed6c623c3f6adc6924a3d2f4e7aabdd3ab32883f5485d'),
            ('qwen2.5-72b-instruct-q4_k_m-00012-of-00012.gguf', 1021870240, '60ae16428f9edb62b60e6c8657ba9344c6fae6ef44c497845dc6a6fd002e4d5b'),
        )),
    'GPT-OSS 120B': (
        'unsloth/gpt-oss-120b-GGUF', 'ff1a82da6ad466e32284fa3d2b86694db3204789',
        (
            ('Q4_K_M/gpt-oss-120b-Q4_K_M-00001-of-00002.gguf', 49630904192, 'b1d7474caa92717b8a7f75e3c1d1006eb40f3bd3591522e5a2b095f36b12757d'),
            ('Q4_K_M/gpt-oss-120b-Q4_K_M-00002-of-00002.gguf', 13137819360, 'b7cc4f7dd8dfd252900d79ab462abc0ad4bf06e4bcf0e59e491b6625bfee36e6'),
        )),
    'Qwen3 235B-A22B': (
        'Qwen/Qwen3-235B-A22B-GGUF', '211e807ecd6d37446a747409108783e39a04e80f',
        (
            ('Q4_K_M/Qwen3-235B-A22B-Q4_K_M-00001-of-00005.gguf', 29742283872, 'ce666f562eb8eefda48eec0aa93680ba40ca5727d0ba9918f3fb1771141375e6'),
            ('Q4_K_M/Qwen3-235B-A22B-Q4_K_M-00002-of-00005.gguf', 29974106496, 'ac73c457aac5993d02444063c976062c70be609c03ca6584d0c3be0632e79ce6'),
            ('Q4_K_M/Qwen3-235B-A22B-Q4_K_M-00003-of-00005.gguf', 29933980640, '6357074e14a748446c2b0dcc64a1a7c64b1c124fbfb9cb48114147645d3310fe'),
            ('Q4_K_M/Qwen3-235B-A22B-Q4_K_M-00004-of-00005.gguf', 29936094304, '2eb47718eaeeebee3726cd2ca4ac11b5768faded5d7adddec5b754aeb7c387dd'),
            ('Q4_K_M/Qwen3-235B-A22B-Q4_K_M-00005-of-00005.gguf', 22567608864, 'dbe2c7547c0d397d2ef16e08218a586383771dc12e9678cfd6fa8cc23e94e8f8'),
        )),
    'DeepSeek R1 671B': (
        'unsloth/DeepSeek-R1-GGUF', '4dab99fdb3fea560e5a402b49c6ef11e025321a8',
        (
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00001-of-00009.gguf', 48339779936, 'd111d9e28b4035e6781906b6451b7866737b4a4ee734baa1575c55d8aa1b4200'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00002-of-00009.gguf', 49429396320, 'bc15645dcad23f664f5186a261752cf360af289da0e5701d47330763a8a30ef5'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00003-of-00009.gguf', 49527312640, '5153167c9e62ca5e8c14e804506dd8a1020cc824e88166ae50f4d2cdad039399'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00004-of-00009.gguf', 48272509536, '26e3849c55a2d51e2bdaca9b9fc18b3a07f27513454c3eef9b3f95050d3a2878'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00005-of-00009.gguf', 49422027488, 'b0c741ab4e2960b574e4735a1e847a159e3371213d5be2b189d1d2ffd6388298'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00006-of-00009.gguf', 48272509536, 'e081b8ee5458c37dc891d1b0a93d9b7f4c14285a52feb1083a75c489a06a8e00'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00007-of-00009.gguf', 49429396320, 'e4673ab73c3b3b6dbc971c511ee63b9daf03cb9aa173817616eb60c824f3434b'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00008-of-00009.gguf', 46938773696, 'b960c2e008db2cdda42e163bda1187ca9516c6248fa14d71671a9c4993c7e401'),
            ('DeepSeek-R1-Q4_K_M/DeepSeek-R1-Q4_K_M-00009-of-00009.gguf', 14798482144, 'a2cedd446437830456b9378410560f2bf7f1041cab6a929b14330c1112706d47'),
        )),
}
