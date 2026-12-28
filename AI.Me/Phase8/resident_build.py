"""Apply the resident protocol to the existing local Zonos CLI build."""
def patch(source):
    if 'AIME_READY' in source:return source
    def change(old,new):
        nonlocal source
        assert source.count(old)==1,old
        source=source.replace(old,new)
    change('double headroom_db = -1.0) {','double headroom_db = -1.0, zac_model * cached = nullptr) {')
    change('        zac_model dm;\n        if (!zac_load(dm, zac_path.c_str(), use_gpu)) {','''        zac_model tmp_decoder;
        zac_model & dm = cached ? *cached : tmp_decoder;
        if (!cached && !zac_load(dm, zac_path.c_str(), use_gpu)) {''')
    change('        zac_free(dm);\n        if (!written)', '        if (!cached) zac_free(dm);\n        if (!written)')
    change('    if (do_tts) {\n        zonos3_prompt prompt;', '''    if (do_tts) {
        const bool resident = text == "@resident" && !strcmp(argv[3],"@resident") && !strcmp(argv[4],"@output.wav");
        zac_model decoder;
        if (resident && !zac_load(decoder, zac_path.c_str(), use_gpu)) return 1;
        for (;;) {
        if (resident) {
            printf("AIME_READY\\n"); fflush(stdout);
            if (!std::getline(std::cin,out_codes) || !std::getline(std::cin,text)) break;
            if (text.empty() || !ends_with(out_codes,".wav")) return 2;
            max_frames = std::min(640,std::max(100,50+int(text.size())*3));
        }
        zonos3_prompt prompt;''')
    change('''zac_path, use_gpu, headroom_db);
        zonos3_model_free(model);
        return emitted ? 0 : 1;''','''zac_path, use_gpu, headroom_db, resident ? &decoder : nullptr);
        if (!emitted) return 1;
        if (!resident) break;
        }
        if (resident) zac_free(decoder);
        zonos3_model_free(model);
        return 0;''')
    return source
