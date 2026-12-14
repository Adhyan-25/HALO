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
    'Qwen2.5 Coder 7B': (
        'Qwen/Qwen2.5-Coder-7B-Instruct-GGUF', '13fb94bfda8c8cf22497dc57b78f391a9acb426a',
        (
            ('qwen2.5-coder-7b-instruct-q4_k_m.gguf', 4683073536, '509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c'),
        )),
    'Qwen2.5 Coder 14B': (
        'Qwen/Qwen2.5-Coder-14B-Instruct-GGUF', 'd0a692ef765eefbf2fabb130b3cb2e8917e3d225',
        (
            ('qwen2.5-coder-14b-instruct-q4_k_m.gguf', 8988110272, 'c1e659736d89ac1065fb495330fb824d94001974a4bfa78e7270e43476a8d940'),
        )),
    'Qwen2.5 Coder 32B': (
        'Qwen/Qwen2.5-Coder-32B-Instruct-GGUF', '9d3053fce650fe1cdbdb75998c2a87add9d178ef',
        (
            ('qwen2.5-coder-32b-instruct-q4_k_m.gguf', 19851335872, '4d64b316b5e6319d9613e0d97935d9ebd631fc7e334da400d00085eca749d085'),
        )),
    'Qwen3 Coder 30B-A3B': (
        'unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF', 'b17cb02dd882d5b6ab62fc777ad2995f19668350',
        (
            ('Qwen3-Coder-30B-A3B-Instruct-Q4_K_M.gguf', 18556689568, 'fadc3e5f8d42bf7e894a785b05082e47daee4df26680389817e2093056f088ad'),
        )),
    'Qwen3 Coder Next 80B': (
        'unsloth/Qwen3-Coder-Next-GGUF', 'ce09c67b53bc8739eef83fe67b2f5d293c270632',
        (
            ('Qwen3-Coder-Next-Q4_K_M.gguf', 48528320544, '9e6032d2f3b50a60f17ce8bf5a1d85c71af9b53b89c7978020ae7c660f29b090'),
        )),
    'Qwen3 Coder 480B-A35B': (
        'unsloth/Qwen3-Coder-480B-A35B-Instruct-GGUF', 'b86deeefd82f1a3374c5536dfc1dd0ce27ac092d',
        (
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00001-of-00006.gguf', 49973553312, '47c7a389014e2b355d8a7d22cb9a1e7a3e8d320d2c41478f9f22b57e385c24c2'),
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00002-of-00006.gguf', 49768927168, '2ed1501a15c36be304e7599f9e02e6bd16ecd67a1e59c35144a63d5f77cf924a'),
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00003-of-00006.gguf', 48862488352, '3cae399c40bdc4873e326a0c4f2e6d48f6fccb11eedddaf894436526984cebfe'),
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00004-of-00006.gguf', 48952192064, '966ff0058ea3f5e849cb2161b5ce90d9cbee478ccb8f142ac54f14c1fd58bb12'),
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00005-of-00006.gguf', 49721298176, 'e896375ba530a21fd526ad0b8ede091501ea3361cd02d134aea32428c75614bf'),
            ('Q4_K_M/Qwen3-Coder-480B-A35B-Instruct-Q4_K_M-00006-of-00006.gguf', 42780367136, '6722d06717918499719e125206b3b5d4ff886dd532acf5a1a0749d59803d3ddb'),
        )),
    'Kimi K2 1T': (
        'unsloth/Kimi-K2-Instruct-GGUF', '23bf90d8196ddfcb3328a6f60c99a9bdb5c1dadf',
        (
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00001-of-00013.gguf', 46277069344, 'ff41936f7e6043934f9c2ac1748a00533ff2be95f747a4ef603ec92b935a22b7'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00002-of-00013.gguf', 49179106304, 'aaaa02c3e79a075a42d703c384025457c0e44866091cd97c1de68cf473d51fb7'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00003-of-00013.gguf', 49505150304, '3a76cfd4c37b124dc9ef647e34876f43c01595f96bf60a116d3d492d57130069'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00004-of-00013.gguf', 47772070976, 'd14ace9e892308fb35b67c6acae705b53b2bf49d77803f655c63f6cbac0d0967'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00005-of-00013.gguf', 46325998784, '457ad2e0647b0c39a3f618138df6a19f00b1a8ef7d79be07b74b8847a593e264'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00006-of-00013.gguf', 47721995360, 'fa2ebe991a3479e5bbafdef396eaafbba44f017557a67d3e395953dffd424f93'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00007-of-00013.gguf', 47772070976, 'c363718f2001eb8da71bda89bf16d0735d8299d825ba9e365bccb18e46aaca77'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00008-of-00013.gguf', 49505150304, '2ab9664b227dbc228539bbe8c31f7c984d2f6bf4b06a091c69ae287770bdf3c1'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00009-of-00013.gguf', 47783109824, '3781496e9eace0aa8da8ac312c70349a2ac415f92e25adc017c5de74c6bfc8f5'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00010-of-00013.gguf', 49505150304, 'e0c2c56c898ee7072a8ba207d9827ff85573ebe9eebafb9ab9f67cd6478c9fb6'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00011-of-00013.gguf', 47721995360, '4cf84316ddc630d4b0550da851dc20e691167918dbde07d1ff6679f4ffa27e08'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00012-of-00013.gguf', 47507141568, 'b1679efc66126b7cdecf6a746c2be032bb15a2d960bc43d504aae665f92982ed'),
            ('Q4_K_M/Kimi-K2-Instruct-Q4_K_M-00013-of-00013.gguf', 44205761120, '386318edacaf1c2581a31b78a3258e1809129ace5cdce92ff93fd41c3e5676a9'),
        )),
}
