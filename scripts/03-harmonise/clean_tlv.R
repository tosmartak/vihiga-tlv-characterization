# Vihiga TLV: one governed cleaning, feature and dictionary build.
# Raw exports are immutable. Scientific rules: docs/data-cleaning-decisions.md.
# Run from this checkout: Rscript --vanilla scripts/03-harmonise/clean_tlv.R --candidate

if (sys.nframe() == 0L && !identical(commandArgs(TRUE), "--candidate"))
  stop("Use --candidate. This cleaner only writes isolated candidate artifacts and cannot publish a scientific release.", call.=FALSE)

tlv_root <- function() {
  a <- grep("^--file=", commandArgs(FALSE), value=TRUE)
  if (length(a) && basename(sub("^--file=", "", a[1])) == "clean_tlv.R")
    return(normalizePath(file.path(dirname(sub("^--file=", "", a[1])), "../.."), winslash="/"))
  normalizePath(getwd(), winslash="/")
}
TLV_ROOT <- tlv_root()
lib_root<-file.path(TLV_ROOT,"renv/library")
r_minor<-paste0("R-",R.version$major,".",strsplit(R.version$minor,".",fixed=TRUE)[[1]][1])
lib_candidates<-unique(c(Sys.getenv("TLV_R_LIBRARY",unset=""),
  file.path(lib_root,r_minor,R.version$platform),
  file.path(list.dirs(lib_root,full.names=TRUE,recursive=FALSE),r_minor,R.version$platform)))
lib_candidates<-lib_candidates[nzchar(lib_candidates)&dir.exists(lib_candidates)]
if(length(lib_candidates)!=1L)stop("Restore the project renv library before running; TLV_R_LIBRARY may specify an explicit restored library.",call.=FALSE)
project_library<-normalizePath(lib_candidates,winslash="/")
.libPaths(c(project_library,.libPaths()))
invisible(Sys.setlocale("LC_CTYPE", if (.Platform$OS.type=="windows") ".UTF-8" else "C.UTF-8"))
needed <- c("readxl","dplyr","jsonlite","digest","openxlsx2")
stopifnot(all(vapply(needed, requireNamespace, logical(1), quietly=TRUE)))
lock<-jsonlite::read_json(file.path(TLV_ROOT,"renv.lock"))
for(p in needed) {
  if(!startsWith(normalizePath(find.package(p),winslash="/"),paste0(project_library,"/"))||
     as.character(utils::packageVersion(p))!=lock$Packages[[p]]$Version)
    stop(p," must match the project's renv.lock in its project library.",call.=FALSE)
}

tlv_assert <- function(ok, message) { if (!isTRUE(ok)) stop(message, call.=FALSE); invisible(TRUE) }
txt <- function(x) { x <- as.character(x); x[is.na(x)] <- ""; x }
plain <- function(x) trimws(gsub("[[:space:]]+", " ", txt(x)))
json_array <- function(x) as.character(jsonlite::toJSON(unname(x), auto_unbox=FALSE, na="null"))
bind <- function(x) dplyr::bind_rows(x)
id <- function(prefix, ...) {
  args <- list(...); z <- do.call(paste, c(args, sep="\034"))
  paste0(prefix, vapply(z, function(s) substr(digest::digest(s,algo="sha256",serialize=FALSE),1,20), ""))
}
num <- function(x, integer=FALSE, name="value") {
  missing <- is.na(x) | x==""
  y <- suppressWarnings(as.numeric(x))
  tlv_assert(!any(!missing & (!is.finite(y) | is.na(y))), paste("Non-numeric",name))
  if(integer) tlv_assert(all(is.na(y) | abs(y-round(y))<1e-9),paste("Non-integer",name))
  if(integer) as.integer(y) else y
}
date_iso <- function(x, name="date") {
  y <- as.Date(x, format="%Y-%m-%d")
  tlv_assert(all(is.na(x) | x=="" | (!is.na(y) & format(y,"%Y-%m-%d")==x)),paste("Non-ISO",name))
  y
}
read_book <- function(path) {
  sheets <- readxl::excel_sheets(path)
  out <- setNames(lapply(sheets,function(s) as.data.frame(readxl::read_excel(path,sheet=s,
    col_types="text", na="", trim_ws=FALSE, .name_repair="minimal"),stringsAsFactors=FALSE)),sheets)
  # FormShare writes explicit empty shared-string values (<v/>) in raw exports.
  # readxl 1.6.0 interprets those as shared-string index 0 ("surveyid").
  # Restore ONLY cells proved empty in source XML; do not replace that text
  # globally. No source workbook is changed. Independently checked with openpyxl.
  members<-unzip(path,list=TRUE)$Name;restored<-integer(length(sheets))
  for(i in seq_along(sheets)) {
    member<-paste0("xl/worksheets/sheet",i,".xml")
    tlv_assert(member %in% members,"Unexpected worksheet member layout")
    con<-unz(path,member,open="r");xml<-paste(readLines(con,warn=FALSE),collapse="");close(con)
    pat<-'<c\\b[^>]*\\bt="s"[^>]*>\\s*(<v\\s*/>|<v>\\s*</v>)\\s*</c>'
    cells<-regmatches(xml,gregexpr(pat,xml,perl=TRUE))[[1]]
    if(length(cells)) {
      address<-sub('.*\\br="([A-Z]+[0-9]+)".*','\\1',cells,perl=TRUE)
      row<-as.integer(sub("^[A-Z]+","",address))-1L
      col<-vapply(strsplit(sub("[0-9]+$","",address),""),function(a) {
        n<-0L;for(k in utf8ToInt(paste(a,collapse="")))n<-26L*n+k-64L;n
      },integer(1))
      tlv_assert(all(row>=1&row<=nrow(out[[i]])&col>=1&col<=ncol(out[[i]])),"Empty XML cell outside imported range")
      for(j in seq_along(row))out[[i]][row[j],col[j]]<-NA_character_
      restored[i]<-length(row)
    }
  }
  attr(out,"xml_empty_cells_restored")<-setNames(restored,sheets)
  for(s in sheets) tlv_assert(!anyDuplicated(names(out[[s]])),paste("Duplicate header",path,s))
  out
}
sha <- function(path) digest::digest(file=path,algo="sha256",serialize=FALSE)
INPUTS <- c(S1="vihiga_tlv_characterization_s1_12122024.xlsx",
            S2="vihiga_tlv_characterization_s2_12052025.xlsx",
            S3="vihiga_tlv_characterization_s3_24102025.xlsx")
RAW_SHA <- c(S1="19415cf4d65a8a805d97354aa86f1fc1e18a1873f62c6308eae41a39ce9bb924",
             S2="04efcdc5031cc1221d0a5b35df4040c88eb20aec4e80fedfefc1288452f6a394",
             S3="1b0b306f369bceb479dc54df9ce33041da405cdc816cc0652f191984184ee53c")
FORM_SHA <- c(S1="ff445fc9fef9fb9be5c207697dd06cb8c111e33fddb593311fafd898c5c54428",
              S2="8a547598bc1ebc128631d51ef7d6712b968971e56925560c4b9043ba8b9b1046",
              S3="962177617d780eb40b8a794526994747e425f778810b16a01469dbb47ea57587")

# Metadata remains one source of truth for processing and both dictionary views.
new_state <- function(root=TLV_ROOT) {
  e <- new.env(parent=emptyenv()); e$root <- root; e$tables <- list(); e$definitions <- list()
  e$table_info <- list(); e$processing <- list(); e$forms <- list(); e$roles <- list()
  e$context_cache<-new.env(parent=emptyenv())
  e$availability <- list(); e$counts <- list(); e$comparisons <- list(); e$status <- list()
  e
}
define <- function(e,table,variable,label,type="character",unit="",logic="",source="",choices=NULL,notes="") {
  e$definitions[[paste(table,variable,sep="::")]] <- list(table=table,variable=variable,
    label=plain(label),type=type,unit=unit,choices=if(is.null(choices)) "" else json_array(choices),
    logic=plain(logic),source=source,notes=plain(notes))
}
key_definition <- function(e,table,k) {
  defs <- list(
    season=c("Source season", "integer", "", "Season identified by the explicit source filename; not the calendar year of every event."),
    location=c("Evaluation location", "character / nominal", "", "Confirmed site; not a randomized environmental treatment."),
    species_group=c("Accepted source crop group", "character / nominal", "", "Source grouping retained; not a new taxonomic determination."),
    entry_id=c("Stable entry key", "character / identifier", "", "Digest of accepted crop group and exact external-choice entry code; not a seed-lot ID."),
    entry_name=c("Source entry name", "character", "", "Exact external-choice name; no automatic spelling/taxonomic correction."),
    entry_label=c("Source entry display label", "character", "", "Exact external-choice label; may differ from the name used in source identifiers."),
    environment_id=c("Location-season key", "character / identifier", "", "Identifies one of six observed environments."),
    block=c("Field block", "integer / identifier", "", "Three common spatial blocks within an environment; re-randomized between seasons."),
    bed_id=c("Seasonal field-bed key", "character / identifier", "", "Environment, entry and block. Field stages share this seasonal bed, not a physical bed across seasons."),
    batch_id=c("Logical germination-batch key", "character / identifier", "", "Environment and entry, excluding field block. Not a separately documented physical seed-lot ID."),
    sample_id=c("Stage-specific sample key", "character / identifier", "", "Digest of season, source table and source row UUID; no repeated-plant identity across stages."),
    parent_fruit_id=c("Parent sampled-fruit key", "character / identifier", "", "Join to seed-bearing-unit sample_id using season, submission and exported parent row ID, not fruit position."),
    sample_position=c("Recorded sample position", "integer / locator", "", "Repeat position, not independent field replication or anatomical leaf number."),
    measurement_basis=c("Measurement/aggregation basis", "character / nominal", "", "Distinguishes repeated samples, direct S1 values and equal-fruit-weighted seed summaries.")
  )
  z <- defs[[k]]; if(is.null(z)) return(FALSE)
  choices <- switch(k,season=1:3,location=c("Emmaloba","Essunza"),block=1:3,
    species_group=unique(e$entries$species_group),NULL)
  define(e,table,k,z[1],z[2],z[3],z[4],"Seasonal maintable and external choice lists; approved design.",choices)
  TRUE
}
add_table <- function(e,name,x,key,grain,purpose) {
  x <- as.data.frame(x,stringsAsFactors=FALSE)
  tlv_assert(all(key %in% names(x)),paste("Missing keys",name))
  tlv_assert(!anyDuplicated(x[key]),paste("Duplicate clean key",name))
  for(k in names(x)) if(is.null(e$definitions[[paste(name,k,sep="::")]]))
    tlv_assert(key_definition(e,name,k),paste("Undocumented output column",name,k))
  if(nrow(x)) x <- x[do.call(order,c(x[key],list(na.last=TRUE,method="radix"))),,drop=FALSE]
  rownames(x) <- NULL; e$tables[[name]] <- x
  e$table_info[[name]] <- list(table=name,rows=nrow(x),columns=ncol(x),primary_key=key,grain=grain,purpose=purpose)
  invisible(x)
}

parse_roles <- function(form, season) {
  survey <- form$survey; stack <- list(); out <- list(); containers <- list(); end_count <- 0L
  for(i in seq_len(nrow(survey))) {
    r <- lapply(as.list(survey[i,,drop=FALSE]),function(v) txt(v)[1]); typ <- r$type
    if(typ=="") next
    if(grepl("^end ",typ)) {
      tlv_assert(length(stack)>0,paste("Unbalanced form",season,i))
      p <- stack[[length(stack)]]
      tlv_assert(sub("^end ","",typ)==sub("^begin ","",p$type) && r$name==p$name,
                 paste("Mismatched end marker",season,i))
      stack <- head(stack,-1); end_count <- end_count+1L; next
    }
    r$season <- season; r$excel_row <- i+1L; r$ancestors <- stack
    reps <- Filter(function(x)x$type=="begin repeat",stack)
    r$table <- if(length(reps)) tail(reps,1)[[1]]$name else "maintable"
    r$stage <- if(length(reps)) reps[[1]]$name else "maintable"
    if(grepl("^begin ",typ)) {containers[[r$name]]<-r;stack[[length(stack)+1L]]<-r;next}
    if(r$name!="") out[[r$name]] <- r
  }
  tlv_assert(!length(stack),paste("Unclosed form",season))
  attr(out,"containers") <- containers; attr(out,"end_count") <- end_count
  out
}
refs <- function(s) {
  m <- gregexpr("\\$\\{[^}]+\\}",txt(s),perl=TRUE)
  unique(gsub("^\\$\\{|\\}$","",regmatches(txt(s),m)[[1]]))
}
options_for <- function(e,season,q,species=NULL) {
  if(!grepl("^select_(one|multiple) ",q$type)) return(data.frame())
  list_name <- sub("^select_(one|multiple) ","",q$type)
  z <- e$forms[[season]]$choices
  z <- z[!is.na(z$list_name) & z$list_name==list_name,,drop=FALSE]
  if(!is.null(species) && nzchar(q$choice_filter)) {
    filter_cols <- grep("_filter$",names(z),value=TRUE)
    keep <- vapply(seq_len(nrow(z)),function(i) species %in% txt(unlist(z[i,filter_cols,drop=FALSE])),logical(1))
    z <- z[keep,,drop=FALSE]
  }
  z
}
lookup <- function(e,s,qname,ctx) {
  v <- ctx[[qname]]; if(is.null(v) || !length(v) || is.na(v) || v=="") return(NA_character_)
  q <- e$roles[[s]][[qname]]
  if(!is.null(q) && grepl("^select_one ",q$type)) {
    z <- options_for(e,s,q,ctx$crop_species)
    j <- match(v,z$label); if(is.na(j)) j<-match(v,z$name)
    if(!is.na(j)) return(z$name[j])
  }
  as.character(v)
}
# Restricted ODK boolean grammar; no source expression is evaluated as R code.
predicate <- function(expr, get) {
  if(!nzchar(expr)) return(TRUE)
  pat <- "\\$\\{[^}]+\\}|'[^']*'|>=|<=|!=|=|>|<|\\band\\b|\\bor\\b|\\(|\\)|-?[0-9]+(?:\\.[0-9]+)?"
  tlv_assert(!nzchar(trimws(gsub(pat,"",expr,perl=TRUE))),paste("Unsupported ODK predicate syntax",expr))
  tok <- regmatches(expr,gregexpr(pat,expr,perl=TRUE))[[1]]; pos<-1L
  atom <- function() {
    t <- tok[pos];pos<<-pos+1L
    if(t=="(") {v<-parse_or();tlv_assert(tok[pos]==")","Bad predicate parenthesis");pos<<-pos+1L;return(v)}
    if(grepl("^\\$",t)) return(get(gsub("^\\$\\{|\\}$","",t)))
    if(startsWith(t,"'")) return(substr(t,2,nchar(t)-1))
    as.numeric(t)
  }
  comparison <- function() {
    a<-atom();op<-tok[pos];pos<<-pos+1L;b<-atom()
    if(is.na(a)||is.na(b)) return(NA)
    if(op %in% c(">","<",">=","<=")) {a<-as.numeric(a);b<-as.numeric(b)}
    switch(op,"="=a==b,"!="=a!=b,">"=a>b,"<"=a<b,">="=a>=b,"<="=a<=b,
           stop("Unsupported ODK predicate",call.=FALSE))
  }
  primary <- function() if(tok[pos]=="(") atom() else comparison()
  parse_and <- function(){v<-primary();while(pos<=length(tok)&&tok[pos]=="and"){pos<<-pos+1L;w<-primary();v<-v&w};v}
  parse_or <- function(){v<-parse_and();while(pos<=length(tok)&&tok[pos]=="or"){pos<<-pos+1L;w<-parse_and();v<-v|w};v}
  ans<-parse_or();tlv_assert(pos>length(tok),paste("Unparsed ODK expression",expr));ans
}
applicable <- function(e,s,q,ctx,seen=character()) {
  if(is.null(q)) return(FALSE)
  if(q$name %in% seen) return(TRUE)
  rules <- c(vapply(q$ancestors,function(a)a$relevant,""),q$relevant)
  ans <- TRUE
  for(rule in rules[nzchar(rules)]) {
    # A repeat controller outside its own question domain cannot activate children.
    for(r in refs(rule)) if(!r %in% c("stage","crop_species","plot","crop_variety","crop_variety_rep")) {
      parent <- e$roles[[s]][[r]]
      if(!is.null(parent) && !isTRUE(applicable(e,s,parent,ctx,c(seen,q$name)))) return(FALSE)
    }
    a <- predicate(rule,function(n)lookup(e,s,n,ctx));ans<-ans&a
    if(identical(ans,FALSE)) break
  }
  ans
}
role_logic <- function(e,name) {
  rules<-list()
  for(s in names(INPUTS)) {
    q<-e$roles[[s]][[name]];if(is.null(q))next
    gates<-c(vapply(q$ancestors,function(a)a$relevant,""),q$relevant);gates<-gates[nzchar(gates)]
    body<-paste0(plain(q$hint),if(nzchar(q$hint))". ","Applies when ",paste(gates,collapse=" AND "),".",
      if(nzchar(q$constraint))paste0(" Source constraint: ",q$constraint,"."))
    if(grepl("^select_",q$type)&&nzchar(q$choice_filter)) {
      for(sp in unique(e$entries$species_group)) {
        z<-options_for(e,s,q,sp)
        if(nrow(z))body<-paste(body,paste0(sp," options: ",json_array(z$label),"."))
      }
    }
    rules[[s]]<-plain(body)
  }
  bodies<-unique(unlist(rules))
  paste(vapply(bodies,function(body)paste0(paste(names(rules)[unlist(rules)==body],collapse="/"),": ",body),""),collapse=" | ")
}

load_sources <- function(e) {
  e$inputs <- list();e$raw<-list();e$meta<-list()
  cv<-read.csv(file.path(e$root,"instruments/choice-lists/crop_variety.csv"),
    colClasses="character",check.names=FALSE,na.strings="",fileEncoding="UTF-8-BOM")
  e$entries<-data.frame(species_group=cv$choice_filter,entry_name=cv$name,entry_label=cv$label,
    stringsAsFactors=FALSE)
  e$entries$entry_id<-id("entry_",e$entries$species_group,e$entries$entry_name)
  tlv_assert(nrow(e$entries)==39&&!anyDuplicated(e$entries$entry_id),"Entry roster must have 39 unique entries")
  for(s in names(INPUTS)) {
    rp<-file.path(e$root,"data/raw",INPUTS[[s]]);fp<-file.path(e$root,"instruments/xlsforms",INPUTS[[s]])
    tlv_assert(identical(sha(rp),unname(RAW_SHA[s])),paste("Unreviewed raw source fingerprint",s))
    tlv_assert(identical(sha(fp),unname(FORM_SHA[s])),paste("Unreviewed form fingerprint",s))
    e$inputs[[s]]<-list(raw=rp,raw_sha256=sha(rp),form=fp,form_sha256=sha(fp))
    e$raw[[s]]<-read_book(rp);e$forms[[s]]<-read_book(fp);e$roles[[s]]<-parse_roles(e$forms[[s]],s)
    allnames<-names(e$roles[[s]])
    for(q in e$roles[[s]]) for(r in refs(paste(unlist(q[c("label","hint","relevant","calculation","repeat_count","constraint")]),collapse=" ")))
      tlv_assert(r %in% allnames,paste("Unresolved form reference",s,q$name,r))
    m<-e$raw[[s]]$maintable
    tlv_assert(!anyDuplicated(m$survey_id),paste("Duplicate source submission key",s))
    tlv_assert(nrow(m)==if(s=="S2")1182 else 1170,paste("Unexpected raw submission count",s))
    match_entry<-vapply(seq_len(nrow(m)),function(i) {
      j<-which(e$entries$species_group==m$crop_species[i] &
        (e$entries$entry_name==m$crop_variety[i] | e$entries$entry_label==m$crop_variety[i]))
      tlv_assert(length(j)==1,paste("Ambiguous/unmapped entry",s,m$survey_id[i]));j
    },integer(1))
    st<-options_for(e,s,e$roles[[s]]$stage)
    stmatch<-match(m$stage,st$label);tlv_assert(!anyNA(stmatch),paste("Unknown stage",s))
    m$stage_code<-st$name[stmatch];m$season<-match(s,names(INPUTS))
    m$location<-m$plot;m$species_group<-m$crop_species;m$entry_id<-e$entries$entry_id[match_entry]
    m$entry_name<-e$entries$entry_name[match_entry];m$entry_label<-e$entries$entry_label[match_entry]
    m$block<-num(m$crop_variety_rep,TRUE,"block");tlv_assert(all(m$block %in% 1:3),"Unknown block")
    m$environment_id<-id("env_",m$season,m$location)
    m$bed_id<-id("bed_",m$environment_id,m$entry_id,m$block)
    m$batch_id<-id("batch_",m$environment_id,m$entry_id)
    e$meta[[s]]<-m
    for(t in names(e$raw[[s]])) {
      z<-e$raw[[s]][[t]]
      tlv_assert(all(z$survey_id %in% m$survey_id),paste("Orphan raw rows",s,t))
      tlv_assert(!anyDuplicated(z$rowuuid),paste("Duplicate raw row UUID",s,t))
    }
  }
  e$processing$source_versions<-e$inputs
  e$processing$deployment_limit<-"Four S1 Cowpea germination submissions have older xform ID; exact earlier deployment definition is not independently available. Confirmed cumulative/batch interpretation retained."
  add_table(e,"entries",e$entries,"entry_id","one accepted source entry","Controlled source/display name crosswalk; no inferred taxonomy or seed origin.")
}
KEYS<-c("season","location","species_group","entry_id","entry_name","environment_id","bed_id","batch_id","block")
attach_meta <- function(e,s,table) {
  x<-e$raw[[s]][[table]];m<-e$meta[[s]];j<-match(x$survey_id,m$survey_id)
  for(k in KEYS) x[[k]]<-m[[k]][j]
  x$stage_code<-m$stage_code[j];x$crop_species<-m$crop_species[j]
  x
}
context <- function(e,s,table,row) {
  cachekey<-paste(s,table,row$survey_id,if(table=="seeds_details")row$pod_frt_slq_seed_details_rowid else "",sep="::")
  if(exists(cachekey,envir=e$context_cache,inherits=FALSE))return(get(cachekey,envir=e$context_cache,inherits=FALSE))
  sid<-row$survey_id; m<-e$meta[[s]][match(sid,e$meta[[s]]$survey_id),,drop=FALSE]
  ctx<-as.list(m);ctx$stage<-m$stage_code
  qsample<-e$roles[[s]][[setdiff(names(row),c(KEYS,"survey_id","rowuuid"))[1]]]
  # Load the stage parent with the same submission; source tables are single-row repeats.
  stables<-c("germination","vegetative","inflorescence","fruit","seed","post_harvest")
  for(t in stables) {
    z<-e$raw[[s]][[t]]
    if(!is.null(z)) {j<-match(sid,z$survey_id);if(!is.na(j))ctx[names(z)]<-as.list(z[j,,drop=FALSE])}
  }
  if(table=="seeds_details") {
    z<-e$raw[[s]]$pod_frt_slq_seed_details
    j<-which(z$survey_id==sid & z$pod_frt_slq_seed_details_rowid==row$pod_frt_slq_seed_details_rowid)
    tlv_assert(length(j)==1,"Nested seed has no unique exported fruit parent")
    ctx[names(z)]<-as.list(z[j,,drop=FALSE])
  }
  ctx[names(row)]<-row;ctx$stage<-m$stage_code;ctx$crop_species<-m$crop_species
  assign(cachekey,ctx,envir=e$context_cache);ctx
}
eligible <- function(e,s,table,field,x) {
  q<-e$roles[[s]][[field]];if(is.null(q))return(rep(FALSE,nrow(x)))
  # All deployed measurement gates depend on submission/parent-fruit controls,
  # not on the individual sample value. Evaluate each distinct context once.
  k<-x$survey_id
  if(table=="seeds_details")k<-paste(k,x$pod_frt_slq_seed_details_rowid,sep="::")
  first<-!duplicated(k)
  ans<-vapply(which(first),function(i) {
    ans<-applicable(e,s,q,context(e,s,table,as.list(x[i,,drop=FALSE])))
    tlv_assert(!is.na(ans),paste("Unresolved applicability",s,table,field,x$survey_id[i]));ans
  },logical(1))
  ans[match(k,k[first])]
}
clean_number <- function(e,s,table,field,x,integer=FALSE) {
  v<-num(x[[field]],integer,paste(s,table,field));ok<-eligible(e,s,table,field,x)
  outside<-!ok & !is.na(v)
  # Child measurements outside applicability are not silently erased.
  tlv_assert(!any(outside),paste("Measured value outside form applicability",s,table,field))
  v[!ok]<-NA;v
}

sample_specs <- function() list(
  leaf=list(source="leaf_details",position="leaf_position",counter="no_leaf_sample",
    vars=c(leaf_sample_length="leaf_length_cm",leaf_sample_width="leaf_width_cm")),
  stalk=list(source="stalk_details",position="stalk_position",counter="inflorescence_stalk_sample",
    vars=c(sample_stalk_length="stalk_length_cm")),
  fruit_slq=list(source="fruit_slq_details",position="fruit_slq_position",counter="no_fruit_slq_sample",
    vars=c(fruit_slq_sample_length="fruit_slq_length_cm",fruit_slq_sample_width="fruit_slq_width_cm",fruit_sample_weight="fruit_slq_mass_g")),
  pod=list(source="pod_details",position="pod_position",counter="no_pod_sample",
    vars=c(pod_sample_length="pod_length_cm",pod_sample_width="pod_width_cm")),
  peduncle=list(source="peduncle_details",position="peduncle_position",counter="no_peduncle_sample",
    vars=c(peduncle_sample_pods="pods_per_peduncle")),
  plant_reproductive=list(source="plant_pod_frt_details",position="plant_pod_frt_position",counter="no_plant_pod_frt_sample",
    vars=c(plant_sample_pod_frts="reproductive_units_per_plant",plant_sample_no_of_laterals="laterals_per_plant",plant_sample_main_vine_length="main_vine_length_cm")),
  plant=list(source="plant_details",position="plant_position",counter="no_plant_sample",
    vars=c(plant_sample_height="plant_height_cm",plant_sample_width="plant_breadth_cm",plant_sample_branching="primary_branches_per_plant")),
  seed_bearing_unit=list(source="pod_frt_slq_seed_details",position="pod_frt_slq_seed_position",counter="no_pod_frt_slq_seed_sample",
    vars=c(fruit_sample_length="fruit_length_cm",fruit_sample_width="fruit_width_cm",frt_sample_weight_g="fruit_mass_g",pod_frt_slq_sample_seeds="seeds_per_reproductive_unit")),
  seed=list(source="seeds_details",position="seed_position",counter="no_seeds_to_sample",
    vars=c(sample_seed_length_mm="seed_length_cm",sample_seed_width_mm="seed_width_cm"))
)
measure_unit <- function(v) {
  if(grepl("_cm$",v))"cm" else if(grepl("_g$",v))"g" else if(grepl("_ratio$",v))"dimensionless" else
    if(grepl("_rectangle_proxy_cm2$",v))"cm^2 (rectangular proxy)" else if(v=="seeds_per_kg_fruit")"count/kg whole sampled fruit" else "count"
}
measure_label <- function(e,field,clean) {
  q<-Filter(Negate(is.null),lapply(e$roles,function(r)r[[field]]))[[1]]
  label<-plain(q$label);label<-gsub("\\$\\{[^}]+\\}","",label)
  label<-gsub("\\(mm\\)","(cm)",label)
  if(field=="plant_sample_branching") label<-"Number of primary branches in the sampled Nightshade plant"
  label
}
describe_measure <- function(e,table,field,clean,sources) {
  unit<-measure_unit(clean);q<-Filter(Negate(is.null),lapply(e$roles,function(r)r[[field]]))[[1]]
  iscount<-q$type=="integer";notes<-if(grepl("_mm$",field)||field=="pod_sample_width")"D03: source mm label is wrong; measurements are cm. No rescaling applied." else ""
  if(field=="plant_sample_branching")notes<-"D03: source cm label is wrong; hint specifies primary-branch count."
  if(table=="fruit_slq_samples")notes<-paste(notes,"Recorded fruit/silique block is distinct from the separate pod block; no assumption that their samples are identical.")
  define(e,table,clean,measure_label(e,field,clean),if(iscount)"integer / count" else "double / ratio scale",unit,
    paste(role_logic(e,field),"Missing is not zero; preserve confirmed extremes. Samples are nested within seasonal bed."),
    sources,notes=notes)
}
derive_pairs <- function(e,table,x,pairs) {
  for(p in pairs) {
    a<-p[1];b<-p[2];name<-p[3];proxy<-p[4]
    good<-!is.na(x[[a]]) & !is.na(x[[b]]) & x[[b]]>0
    x[[name]]<-ifelse(good,x[[a]]/x[[b]],NA_real_)
    define(e,table,name,gsub("_"," ",name),"double / ratio scale","dimensionless",
      paste("Within the same recorded sample:",a,"/",b,"; both valid and denominator >0. Missing otherwise. Not ratio of bed means."),
      paste(table,a,b,sep="."),notes="F11; pairing is within this source sample, not across stages.")
    if(!is.na(proxy)&&nzchar(proxy)) {
      x[[proxy]]<-ifelse(good,x[[a]]*x[[b]],NA_real_)
      define(e,table,proxy,gsub("_"," ",proxy),"double / ratio scale","cm^2 (rectangular proxy)",
        paste(a,"*",b,"within sample; both positive/valid. No ellipse or leaf-area calibration."),
        paste(table,a,b,sep="."),notes="F12: rectangular size proxy, not measured anatomical area or volume. Avoid redundant multivariate weighting.")
    }
  }
  x
}

# Daily counts are cumulative. Quantiles retain observation intervals, never a
# fabricated terminal event for an unreached threshold.
germ_metrics <- function(day,cumulative,N,declared_first,declared_last) {
  tlv_assert(length(N)==1&&!is.na(N)&&N>0&&N==round(N),"Invalid seeds-sown denominator")
  tlv_assert(length(day)>0&&length(day)==length(cumulative)&&!anyNA(c(day,cumulative)),"Incomplete germination series")
  o<-order(day);day<-day[o];cumulative<-cumulative[o]
  tlv_assert(!anyDuplicated(day)&&all(day>0)&all(day==round(day)),"Invalid germination day positions")
  increment<-diff(c(0,cumulative));left<-c(0,head(day,-1))
  tlv_assert(all(increment>=0)&&all(cumulative<=N),"Decreasing or out-of-range cumulative series")
  G<-tail(cumulative,1);pos<-which(increment>0)
  first<-if(length(pos))day[pos[1]] else NA_integer_
  last<-if(length(pos))day[tail(pos,1)] else NA_integer_
  at_risk<-N-c(0,head(cumulative,-1))
  daily<-data.frame(day=as.integer(day),interval_start_day=as.integer(left),
    cumulative_germinated=as.integer(cumulative),new_germinated=as.integer(increment),
    at_risk_at_interval_start=as.integer(at_risk),
    interval_germination_fraction=ifelse(at_risk>0,increment/at_risk,NA_real_))
  b<-list(seeds_sown=as.integer(N),first_day_declared=as.integer(declared_first),
    last_day_declared=as.integer(declared_last),first_positive_curve_day=as.integer(first),
    last_positive_curve_day=as.integer(last),last_recorded_day=as.integer(tail(day,1)),
    n_recorded_days=as.integer(length(day)),complete_daily_grid=identical(as.integer(day),seq_len(declared_last)),
    first_day_disagrees=if(is.na(first)||is.na(declared_first))NA else first!=declared_first,
    last_day_disagrees=if(is.na(last)||is.na(declared_last))NA else last!=declared_last,
    final_recorded_germinated=as.integer(G),final_recorded_fraction=G/N,
    mean_recorded_germination_day=if(G>0)sum(day*increment)/G else NA_real_,
    observed_germination_span_days=if(G>0)as.integer(last-first) else NA_integer_,
    declared_germination_span_days=as.integer(declared_last-declared_first),
    synchrony_z=if(G>1)sum(increment*(increment-1))/(G*(G-1)) else NA_real_,
    daily_event_entropy=if(G>0)-sum((increment[pos]/G)*log(increment[pos]/G)) else NA_real_)
  for(basis in c("sown","recorded")) for(p in c(.1,.5,.9)) {
    root<-paste0("t",100*p,"_",basis);den<-if(basis=="sown")N else G
    j<-if(den>0)which(cumulative>=p*den)[1] else NA_integer_
    b[[paste0(root,"_status")]]<-if(den==0)"undefined_no_events" else if(is.na(j))"unreached" else "reached"
    b[[paste0(root,"_left_day")]]<-if(is.na(j))NA_integer_ else as.integer(left[j])
    b[[paste0(root,"_right_day")]]<-if(is.na(j))NA_integer_ else as.integer(day[j])
  }
  list(batch=as.data.frame(b,stringsAsFactors=FALSE),days=daily)
}

build_germination <- function(e) {
  parents<-list();daily<-list();mapping<-list();ri<-list()
  for(s in names(INPUTS)) {
    p<-attach_meta(e,s,"germination");d<-e$raw[[s]]$germination_details
    # Prefer block 1, then stable UUID. Copies are compared before selection.
    p<-p[order(p$batch_id,p$block,p$rowuuid),,drop=FALSE]
    for(ix in split(seq_len(nrow(p)),p$batch_id)) {
      signatures<-vapply(ix,function(j) {
        dd<-d[d$survey_id==p$survey_id[j],c("day_position","no_germinated"),drop=FALSE]
        dd<-dd[order(num(dd$day_position,TRUE)),,drop=FALSE];rownames(dd)<-NULL
        digest::digest(list(parent=unname(as.list(p[j,c("sowing_date","no_seeds_planted","days_sow_first_gen","days_sow_last_gen")])) ,daily=dd),algo="sha256")
      },"")
      tlv_assert(length(unique(signatures))==1,paste("Conflicting germination copies",s,p$batch_id[ix[1]]))
      j<-ix[1];r<-p[j,,drop=FALSE];dd<-d[d$survey_id==r$survey_id,,drop=FALSE]
      g<-germ_metrics(num(dd$day_position,TRUE),num(dd$no_germinated,TRUE),
        num(r$no_seeds_planted,TRUE),num(r$days_sow_first_gen,TRUE),num(r$days_sow_last_gen,TRUE))
      tlv_assert(g$batch$complete_daily_grid,"Current source is not a complete declared daily grid")
      k<-r[1,setdiff(KEYS,c("bed_id","block")),drop=FALSE]
      parents[[length(parents)+1L]]<-cbind(k,sowing_date=date_iso(r$sowing_date),g$batch)
      daily[[length(daily)+1L]]<-cbind(batch_id=r$batch_id,g$days)
      mapping[[length(mapping)+1L]]<-data.frame(season=r$season,batch_id=r$batch_id,
        source_survey_id=p$survey_id[ix],source_row_uuid=p$rowuuid[ix],canonical_survey_id=r$survey_id,
        selected=ix==j,signature=signatures,stringsAsFactors=FALSE)
      ri[[length(ri)+1L]]<-data.frame(season=r$season,source_table="germination",survey_id=r$survey_id,
        source_row_uuid=r$rowuuid,field="germination_perc",stored=num(r$germination_perc),
        recomputed=100*g$batch$final_recorded_fraction)
    }
  }
  p<-bind(parents);d<-bind(daily)
  tlv_assert(nrow(p)==234&&!anyDuplicated(p$batch_id),"Expected 234 germination batches")
  e$processing$germination_submission_map<-bind(mapping);e$comparisons$germination<-bind(ri)
  for(v in setdiff(names(p),setdiff(KEYS,c("bed_id","block")))) {
    logic<-switch(v,sowing_date="Matching canonical location-entry-season batch; actual event date, not submission timestamp.",
      seeds_sown="Positive integer source denominator; no field-block replication.",
      first_day_declared="Source declaration retained unchanged, including the documented S1 day-2 declaration.",
      last_day_declared="Source declaration controls the number of daily repeat rows.",
      first_positive_curve_day="Earliest recorded day with positive cumulative count; not a correction of the declaration or proof of the exact biological event time.",
      last_positive_curve_day="Latest recorded interval with positive new germination.",
      first_day_disagrees="Declared first day differs from first positive curve day; NA if comparison unavailable.",
      last_day_disagrees="Declared last day differs from last positive curve day; NA if comparison unavailable.",
      final_recorded_fraction="Last validated cumulative count / seeds_sown; not viability or eventual capacity.",
      mean_recorded_germination_day="sum(day * new_germinated) / final_recorded_germinated. Right endpoints; conditional on recorded germinants, NA when none.",
      observed_germination_span_days="Last positive curve day minus first positive curve day; NA with no events.",
      declared_germination_span_days="Declared last minus declared first; preserved independently of curve-based span.",
      synchrony_z="sum(new_germinated * (new_germinated-1)) / (G*(G-1)); G=recorded final count; undefined for G<2.",
      daily_event_entropy="-sum(p*ln(p)), p=new_germinated/G over positive daily bins; conditional on recorded germinants; no-event NA.",
      complete_daily_grid="Observed day positions exactly 1 through declared last day; no extra monitoring days invented.",
      n_recorded_days="Number of validated recorded daily rows.",last_recorded_day="Maximum recorded day, not an independent administrative monitoring stop.",
      final_recorded_germinated="Final validated cumulative count, never sum of cumulative counts.","")
    if(grepl("^t[159]0_",v))logic<-paste("First observed interval crossing",sub("_.*","",v),
      if(grepl("_sown_",v))"of all seeds sown." else "of the final recorded germinants (conditional).",
      "Interval is (left_day,right_day]; no interpolation. Unreached/undefined endpoints are NA, not last day. Status explicitly distinguishes them.")
    type<-if(inherits(p[[v]],"Date"))"Date / ISO 8601" else if(is.logical(p[[v]]))"logical" else if(is.integer(p[[v]]))"integer" else if(is.numeric(p[[v]]))"double" else "character / nominal"
    unit<-if(v %in% c("seeds_sown","final_recorded_germinated","n_recorded_days"))"count" else
      if(grepl("span",v))"days" else if(grepl("day",v)&&!is.logical(p[[v]]))"days after sowing" else
      if(grepl("fraction|synchrony",v))"dimensionless" else if(v=="daily_event_entropy")"nats" else ""
    define(e,"germination_batches",v,gsub("_"," ",v),type,unit,logic,"germination; germination_details; D02; G01-G08,G10,G12",
      choices=if(is.logical(p[[v]]))c(FALSE,TRUE) else if(endsWith(v,"_status"))c("reached","unreached","undefined_no_events") else NULL)
  }
  day_logic<-c(day="Recorded interval right endpoint (day_position); sorted explicitly, not export row order.",
    interval_start_day="Previous recorded day; baseline cumulative count zero at sowing day 0. A gap produces a wider interval, not an invented daily event.",
    cumulative_germinated="Validated source cumulative no_germinated; integer 0 through seeds_sown.",
    new_germinated="Current cumulative minus previous cumulative, baseline 0. Decreases abort; no clipping.",
    at_risk_at_interval_start="Seeds_sown minus previous cumulative count. Descriptive recorded-series risk set, not a viability model.",
    interval_germination_fraction="New germination / interval-start risk set; NA if risk set zero. An interval probability, not a per-day rate for gaps.")
  for(v in names(day_logic))define(e,"germination_days",v,gsub("_"," ",v),if(v=="interval_germination_fraction")"double" else "integer",
    if(grepl("day",v))"days after sowing" else if(v=="interval_germination_fraction")"dimensionless" else "count",day_logic[[v]],"germination_details; G02,G08")
  add_table(e,"germination_batches",p,"batch_id","one location-entry-season germination batch","End-of-record extent and conditional timing; no independent tray replicates.")
  add_table(e,"germination_days",d,c("batch_id","day"),"one recorded interval per batch","Cumulative trajectory, increments and risk sets.")
}

numeric_summary <- function(v) {
  v<-v[!is.na(v)];n<-length(v)
  if(!n)return(c(n_valid=0,mean=NA,median=NA,sd=NA,min=NA,q1=NA,q3=NA,max=NA,iqr=NA))
  q<-quantile(v,c(.25,.75),type=7,names=FALSE)
  c(n_valid=n,mean=mean(v),median=median(v),sd=if(n>1)sd(v) else NA,min=min(v),
    q1=if(n>1)q[1] else NA,q3=if(n>1)q[2] else NA,max=max(v),iqr=if(n>1)diff(q) else NA)
}
summary_definitions <- function(e,table,source_table,vars,basis="valid sample observations") {
  for(v in vars)for(stat in names(numeric_summary(numeric()))) {
    original<-e$definitions[[paste(source_table,v,sep="::")]]
    define(e,table,paste(v,stat,sep="_"),paste(original$label,"-",stat),if(stat=="n_valid")"integer / count" else "double",
      if(stat=="n_valid")"count" else original$unit,
      paste(stat,"of",basis,"within the seasonal bed (or parent fruit where specified). Missing observations excluded, never zero-filled.",
        "n_valid=0: all summaries NA; n_valid=1: SD, quartiles and IQR NA; sample SD uses n-1; quantiles type 7.",original$logic),
      paste(source_table,v,sep="."),notes=paste("F04,F10;",original$notes))
  }
}
summarise_samples <- function(e,entity,x,vars,group="bed_id",table=paste0(entity,"_summary")) {
  if(!nrow(x))return(NULL)
  keys<-unique(c(KEYS,if(group=="parent_fruit_id")"parent_fruit_id"))
  out<-lapply(split(seq_len(nrow(x)),x[[group]]),function(ix) {
    z<-x[ix[1],keys,drop=FALSE]
    for(v in vars) {
      st<-numeric_summary(x[[v]][ix]);for(n in names(st))z[[paste(v,n,sep="_")]]<-if(n=="n_valid")as.integer(st[[n]]) else st[[n]]
    };z
  })
  summary_definitions(e,table,paste0(entity,"_samples"),vars)
  add_table(e,table,bind(out),group,paste("one",group,"with observed",entity,"measurements"),"Recomputed descriptive summaries; organs/plants do not add independent field replication.")
}

build_samples <- function(e) {
  e$sample_links<-list();e$sample_vars<-list()
  for(entity in names(sample_specs())) {
    spec<-sample_specs()[[entity]];t<-spec$source;table<-paste0(entity,"_samples");pieces<-list();links<-list()
    for(s in names(INPUTS)) {
      if(is.null(e$raw[[s]][[t]]))next
      x<-attach_meta(e,s,t);keep<-rep(TRUE,nrow(x))
      if(s=="S2"&&entity=="leaf") {
        target<-which(x$survey_id=="ESS_Jute mallow_Mtere 010983_rep1_Vegetative" & x$rowuuid=="304ccb01-75a4-47ef-afb7-b71045fd3de5")
        tlv_assert(length(target)==1&&x$leaf_position[target]=="11"&&num(x$leaf_sample_length[target])==1&&num(x$leaf_sample_width[target])==1,"D04 target does not exactly match")
        e$processing$excluded_leaf<-x[target,,drop=FALSE];keep[target]<-FALSE
      }
      z<-x[KEYS];z$sample_id<-id("sample_",s,t,x$rowuuid);z$sample_position<-num(x[[spec$position]],TRUE)
      if(entity=="seed") {
        parent<-e$raw[[s]]$pod_frt_slq_seed_details
        pk<-paste(parent$survey_id,parent$pod_frt_slq_seed_details_rowid,sep="::")
        j<-match(paste(x$survey_id,x$pod_frt_slq_seed_details_rowid,sep="::"),pk)
        tlv_assert(!anyNA(j)&&!anyDuplicated(pk),"Invalid nested seed-parent join")
        z$parent_fruit_id<-id("sample_",s,"pod_frt_slq_seed_details",parent$rowuuid[j])
      }
      for(f in names(spec$vars)) {
        v<-spec$vars[[f]];q<-e$roles[[s]][[f]]
        if(is.null(q))q<-Filter(Negate(is.null),lapply(e$roles,function(rr)rr[[f]]))[[1]]
        z[[v]]<-clean_number(e,s,t,f,x,identical(q$type,"integer"))
        describe_measure(e,table,f,v,paste0("S1-S3:",t,".",f))
      }
      link<-data.frame(season=x$season,source_table=t,survey_id=x$survey_id,source_row_uuid=x$rowuuid,
        sample_id=z$sample_id,bed_id=z$bed_id,excluded=!keep,stringsAsFactors=FALSE)
      links[[length(links)+1L]]<-link;pieces[[length(pieces)+1L]]<-z[keep,,drop=FALSE]
      # Declared counts are tied to their actual parent, including nested fruits.
      parent_table<-if(entity=="seed")"pod_frt_slq_seed_details" else e$roles[[s]][[spec$counter]]$table
      p<-e$raw[[s]][[parent_table]]
      for(g in split(seq_len(nrow(x)),if(entity=="seed")paste(x$survey_id,x$pod_frt_slq_seed_details_rowid) else x$survey_id)) {
        r<-x[g[1],,drop=FALSE];j<-which(p$survey_id==r$survey_id)
        if(entity=="seed")j<-j[p$pod_frt_slq_seed_details_rowid[j]==r$pod_frt_slq_seed_details_rowid]
        tlv_assert(length(j)==1,"Sample has ambiguous counter parent")
        declared<-num(p[[spec$counter]][j],TRUE);observed<-sum(keep[g])
        tlv_assert(!is.na(declared)&&declared==observed,paste("Unresolved declared/observed count",s,t,r$survey_id,declared,observed))
        e$counts[[length(e$counts)+1L]]<-data.frame(season=r$season,source_table=t,survey_id=r$survey_id,
          parent_locator=if(entity=="seed")r$pod_frt_slq_seed_details_rowid else "",declared=declared,
          raw_rows=length(g),excluded=sum(!keep[g]),clean_rows=observed)
      }
    }
    x<-bind(pieces)
    pairs<-switch(entity,
      leaf=list(c("leaf_length_cm","leaf_width_cm","leaf_length_width_ratio","leaf_rectangle_proxy_cm2")),
      pod=list(c("pod_length_cm","pod_width_cm","pod_length_width_ratio","pod_rectangle_proxy_cm2")),
      fruit_slq=list(c("fruit_slq_length_cm","fruit_slq_width_cm","fruit_slq_length_width_ratio","fruit_slq_rectangle_proxy_cm2")),
      plant=list(c("plant_height_cm","plant_breadth_cm","plant_height_breadth_ratio",NA)),
      seed_bearing_unit=list(c("fruit_length_cm","fruit_width_cm","fruit_length_width_ratio","fruit_rectangle_proxy_cm2")),
      seed=list(c("seed_length_cm","seed_width_cm","seed_length_width_ratio","seed_rectangle_proxy_cm2")),list())
    x<-derive_pairs(e,table,x,pairs)
    if(entity=="seed_bearing_unit") {
      x$seeds_per_kg_fruit<-ifelse(!is.na(x$fruit_mass_g)&x$fruit_mass_g>0,1000*x$seeds_per_reproductive_unit/x$fruit_mass_g,NA_real_)
      define(e,table,"seeds_per_kg_fruit","Seeds per kg of the same sampled whole fruit","double","count/kg whole sampled fruit",
        "1000 * seeds_per_reproductive_unit / fruit_mass_g, both from the same source fruit; missing if either unavailable or mass <=0. Not seed yield per bed or recoverable seed mass.","pod_frt_slq_seed_details; F23")
    }
    vars<-setdiff(names(x),c(KEYS,"sample_id","sample_position","parent_fruit_id"));e$sample_vars[[entity]]<-vars
    add_table(e,table,x,"sample_id",paste("one recorded",entity,"sample"),"Valid observed subsamples, retaining the source sampling level.")
    e$sample_links[[entity]]<-bind(links)
    if(entity!="seed")summarise_samples(e,entity,x,vars)
  }
  e$processing$sample_source_map<-bind(e$sample_links);e$processing$repeat_counts<-bind(e$counts)
}

selection_tokens <- function(value,options,multiple=FALSE) {
  if(is.na(value)||value=="")return(character())
  if(!multiple) {tlv_assert(value %in% options,paste("Unmatched single choice",value));return(value)}
  # Only a verified comma-free seasonal option vocabulary permits this split.
  tlv_assert(!any(grepl(",",options,fixed=TRUE)),"Atomic choice contains a comma; explicit parser decision required")
  parts<-trimws(strsplit(value,",",fixed=TRUE)[[1]])
  tlv_assert(length(parts)>0&&!anyDuplicated(parts)&&all(parts %in% options),paste("Unmatched or duplicate multiple choice",value))
  options[options %in% parts]
}

build_field <- function(e) {
  base<-unique(bind(lapply(e$meta,function(m)m[m$stage_code!="Germination",KEYS,drop=FALSE])))
  tlv_assert(nrow(base)==702&&!anyDuplicated(base$bed_id),"Expected 702 seasonal field beds")
  field<-base;states<-list();selections<-list();answers<-list();source_map<-list();assessment<-list()
  stages<-c("vegetative","inflorescence","fruit","seed","post_harvest")
  scalar_names<-unique(unlist(lapply(e$roles,function(rr)names(Filter(function(q)
    q$table %in% stages && (grepl("^select_one ",q$type)||q$type=="date"||q$name=="seed_wt_1000"),rr)))))
  for(v in scalar_names) {
    qq<-Filter(Negate(is.null),lapply(e$roles,function(r)r[[v]]));q<-qq[[1]]
    ordered_descriptor<-v %in% c("spines","lodging","leaf_blade_lobes","flower_branching_habit","fruit_set","fruit_lb_ratio","fruit_flavor","silique_shattering","pod_shattering","seed_shattering","flesh_moisture","flesh_flavor","seed_size")
    typ<-if(q$type=="date")"Date / ISO 8601" else if(v=="seed_wt_1000")"double" else if(ordered_descriptor)"character / ordered descriptor" else "character / nominal"
    field[[v]]<-if(q$type=="date")as.Date(rep(NA_character_,nrow(field))) else if(v=="seed_wt_1000")rep(NA_real_,nrow(field)) else rep(NA_character_,nrow(field))
    opts<-if(grepl("^select_one ",q$type))unique(unlist(lapply(names(INPUTS),function(s) {
      sq<-e$roles[[s]][[v]];if(is.null(sq))character() else options_for(e,s,sq)$label
    }))) else NULL
    define(e,"field_units",v,q$label,typ,if(v=="seed_wt_1000")"g / 1000 seeds" else "",
      paste(role_logic(e,v),"One value per seasonal bed; NA outside applicability or if no observed answer. See field_question_status.",
        if(grepl("^select_one ",q$type))"Single select. Exact labels retained; category order is not a numeric score." else "",
        if(ordered_descriptor)paste("Source-ordered substantive levels:",json_array(setdiff(opts,"Mixture")),". Mixture, if offered, is an unordered special state. No equal spacing or averaged category code; seed-size approximations remain descriptor labels, not measured mm.") else ""),
      paste(q$table,v,sep="."),opts,
      notes=if(v=="sex_type")"All recorded Pumpkin responses are Dioecious. Retain as recorded invariant; no biological recoding or predictor contrast." else "")
  }
  # All non-repeated biological parent questions have an explicit status,
  # including blank Other specifications and generated structural zeros.
  for(s in names(INPUTS))for(t in stages) {
    x<-attach_meta(e,s,t);j<-match(x$bed_id,base$bed_id)
    tlv_assert(!anyNA(j)&&!anyDuplicated(x$bed_id),paste("Invalid field stage join",s,t))
    assessment[[length(assessment)+1L]]<-data.frame(bed_id=x$bed_id,stage=t,present=TRUE)
    source_map[[length(source_map)+1L]]<-data.frame(season=x$season,bed_id=x$bed_id,stage=t,survey_id=x$survey_id,source_row_uuid=x$rowuuid)
    roles<-Filter(function(q)q$table==t,e$roles[[s]])
    for(v in names(roles)) {
      q<-roles[[v]];if(!v %in% names(x))next
      if(q$type %in% c("calculate","note","geopoint"))next
      ok<-eligible(e,s,t,v,x);observed<-!is.na(x[[v]])&x[[v]]!=""
      # Three specification controllers use the literal choice code 'Other';
      # flesh texture uses code 5 in a different stage (D06).
      tlv_assert(!any(!ok&observed),paste("Nonblank answer outside questionnaire gate",s,t,v))
      st<-ifelse(!ok,"structural_not_applicable",ifelse(observed,"observed_valid","asked_unanswered"))
      if(v=="os_flesh_texture")st[x$crop_species=="Pumpkin"]<-"source_control_limitation"
      states[[length(states)+1L]]<-data.frame(bed_id=x$bed_id,question=v,status=st)
      if(grepl("^select_(one|multiple) ",q$type)) {
        mult<-grepl("^select_multiple ",q$type)
        for(i in which(ok)) {
          opts<-options_for(e,s,q,x$crop_species[i])$label
          tokens<-selection_tokens(x[[v]][i],opts,mult)
          answers[[length(answers)+1L]]<-data.frame(bed_id=x$bed_id[i],question=v,
            selection_set=if(observed[i])json_array(tokens) else NA_character_,n_selected=if(observed[i])length(tokens) else NA_integer_)
          if(mult)selections[[length(selections)+1L]]<-data.frame(bed_id=x$bed_id[i],question=v,option=opts,
            selected=if(observed[i])opts %in% tokens else rep(NA,length(opts)))
        }
        if(!mult)field[[v]][j]<-ifelse(ok,as.character(x[[v]]),NA_character_)
      } else if(v %in% scalar_names) {
        val<-if(q$type=="date")date_iso(x[[v]],v) else num(x[[v]],name=v)
        val[!ok]<-NA;field[[v]][j]<-val
      }
    }
  }
  # Add source-defined structural absences, e.g. Pumpkin S1 50% flowering.
  states<-bind(states);fieldq<-unique(states$question)
  grid<-merge(base["bed_id"],data.frame(question=fieldq),by=NULL)
  key<-paste(states$bed_id,states$question);gi<-match(paste(grid$bed_id,grid$question),key)
  tlv_assert(!anyDuplicated(key),"Duplicate field question status")
  grid$status<-states$status[gi]
  source_presence<-bind(source_map);stage_keys<-paste(source_presence$bed_id,source_presence$stage)
  # A missing form question and a source calculation are distinct from an
  # absent stage. In particular S1 direct stalk/architecture fields became
  # calculations in later forms, while the new S1-absent counters did not exist.
  for(s in names(INPUTS)) {
    season_rows<-which(is.na(gi)&base$season[match(grid$bed_id,base$bed_id)]==match(s,names(INPUTS)))
    for(v in unique(grid$question[season_rows])) {
      ix<-season_rows[grid$question[season_rows]==v];q<-e$roles[[s]][[v]]
      if(is.null(q)) {grid$status[ix]<-"question_not_in_season_form";next}
      present<-paste(grid$bed_id[ix],q$table) %in% stage_keys
      grid$status[ix]<-"stage_not_applicable"
      if(q$type=="calculate")grid$status[ix[present]]<-"source_calculated_field" else
        tlv_assert(!any(present),paste("Unexplained missing parent question status",s,v))
    }
  }
  for(v in c("question","status"))define(e,"field_question_status",v,
    if(v=="question")"Source question name" else "Answer/applicability status","character / nominal","",
    if(v=="status")"Uses the matching seasonal field stage, ancestor gates and source controls. Blank does not imply zero. A stage absent by design differs from an unasked question in a present stage." else "Parent biological questions including source repeat counters; source calculations are retained in restricted comparisons.",
    "Seasonal XLSForm roles and matching field-stage tables",if(v=="question")fieldq else c("observed_valid","asked_unanswered","structural_not_applicable","stage_not_applicable","question_not_in_season_form","source_calculated_field","source_control_limitation"),
    notes="question_not_in_season_form means the question does not exist in that form. source_calculated_field marks an S1 direct field changed to a later generated calculation, not an observed direct answer. source_control_limitation identifies Pumpkin's D06 Fruit specification controlled by Seed-stage flesh_texture. All source texture responses are Smooth (firm), not Other; its blank specification is not a missing required measurement.")
  add_table(e,"field_question_status",grid,c("bed_id","question"),"one bed-parent-question pair","Status denominators without repeating a status column beside every field.")
  sel<-bind(selections);ans<-bind(answers)
  multi<-unique(sel$question);alloptions<-unique(sel$option)
  e$processing$categorical_validation<-list(all_valid_answers=nrow(ans),multiselect_answers=sum(ans$question %in% multi))
  # Single-select labels already live in field_units. Do not duplicate them in
  # another analytical answer table solely to increase output volume.
  ans<-ans[ans$question %in% multi,,drop=FALSE]
  for(t in c("categorical_answers","categorical_selections")) {
    define(e,t,"question","Source descriptor question","character / nominal","","Exact deployed question name; join to field_question_status by bed_id and question.","Seasonal XLSForm",unique(ans$question))
  }
  define(e,"categorical_answers","selection_set","Selected labels as an exact JSON array","character / JSON array","",
    "Multiple responses parsed against exact seasonal/species choices. Array follows questionnaire order, not source punctuation order; NA means asked-unanswered. Literal None/Mixture are labels, not missing.","Seasonal descriptor questions; F07",notes="Complete atomic choices and restrictions appear in this row; choice_availability is the corresponding machine-usable data table.")
  define(e,"categorical_answers","n_selected","Number of selected valid options","integer / count","count","Array length for an observed answer; NA for asked-unanswered. Single select has one.","categorical_answers.selection_set")
  define(e,"categorical_selections","option","One available colour label","character / nominal","","Exact option offered for this bed's species and season. No row means unoffered or question inapplicable; join question status before interpreting absence.","Seasonal eight colour choice lists",alloptions)
  define(e,"categorical_selections","selected","Was the available option selected?","logical","","TRUE selected, FALSE available but unselected, NA asked-unanswered. Structural absence/unavailable option has no indicator row.","Matching validated source multiselect",c(FALSE,TRUE))
  add_table(e,"categorical_answers",ans,c("bed_id","question"),"one applicable multiselect descriptor answer","Canonical multiple-selection sets; single-select descriptors are in field_units.")
  add_table(e,"categorical_selections",sel,c("bed_id","question","option"),"one available option per applicable multiselect question-bed","Long binary indicators; unavailable options never become false.")
  # Choices of multiselects also have their own dictionary rows, with complete
  # universes and seasonal/species restrictions instead of observed-only lists.
  for(v in multi) {
    q<-e$roles$S1[[v]];opts<-unique(unlist(lapply(names(INPUTS),function(s)options_for(e,s,e$roles[[s]][[v]])$label)))
    e$processing$multiselect_definitions[[v]]<-list(label=q$label,choices=opts,logic=role_logic(e,v))
  }
  # Both long categorical variables carry their complete atomic vocabulary and
  # per-question restrictions in the same dictionary row, without a Choices tab.
  for(t in c("categorical_answers","categorical_selections")) {
    v<-if(t=="categorical_answers")"selection_set" else "option"
    qnames<-if(t=="categorical_answers")unique(ans$question) else multi
    universes<-lapply(qnames,function(n) {
      unique(unlist(lapply(names(INPUTS),function(s)options_for(e,s,e$roles[[s]][[n]])$label)))
    });names(universes)<-qnames
    key<-paste(t,v,sep="::");e$definitions[[key]]$choices<-json_array(unique(unlist(universes)))
    e$definitions[[key]]$notes<-paste(e$definitions[[key]]$notes,
      "Choices lists allowed atomic labels (not whole serialized combinations). Per-question allowed labels:",
      as.character(jsonlite::toJSON(universes,auto_unbox=FALSE)),
      "Apply season/species restrictions in choice_availability before interpreting any answer or FALSE indicator; all eight multiselects are explicit there.")
    e$definitions[[key]]$logic<-paste(e$definitions[[key]]$logic,
      "Full seasonal/species restrictions for these eight questions:",paste(vapply(multi,function(n)paste(n,role_logic(e,n)),""),collapse=" | "))
  }
  # Sowing is a many-to-one batch join, never a new germination replicate.
  b<-e$tables$germination_batches;k<-match(field$batch_id,b$batch_id);tlv_assert(!anyNA(k),"Field bed has no germination origin")
  for(v in scalar_names[vapply(scalar_names,function(v)inherits(field[[v]],"Date"),logical(1))]) {
    nv<-paste0(v,"_das");field[[nv]]<-as.integer(field[[v]]-b$sowing_date[k])
    tlv_assert(all(is.na(field[[nv]])|field[[nv]]>=0),paste("Event before sowing",v))
    define(e,"field_units",nv,paste(e$definitions[[paste("field_units",v,sep="::")]]$label,"- days after sowing"),"integer","days after sowing",
      paste(v,"minus matching batch sowing_date. Both required; no transplantation or degree-day interpretation.",role_logic(e,v)),paste("field_units",v,"germination_batches.sowing_date"),notes="F13; seed regeneration across seasons limits causal attribution.")
  }
  durations<-list(first_to_50_flowering_days=c("date_first_flower","date_50_flowering"),
    flowering50_to_fruiting50_days=c("date_50_flowering","fruiting_date"),
    fruiting50_to_maturity_days=c("fruiting_date","maturity_date"),
    first_flower_to_maturity_days=c("date_first_flower","maturity_date"),
    first_flower_to_first_harvest_days=c("date_first_flower","first_harvest_date"),
    maturity_to_first_harvest_days=c("maturity_date","first_harvest_date"),
    recorded_harvest_span_days=c("first_harvest_date","last_harvest_date"))
  for(v in names(durations)) {
    pair<-durations[[v]];field[[v]]<-as.integer(field[[pair[2]]]-field[[pair[1]]])
    if(v!="maturity_to_first_harvest_days")tlv_assert(all(is.na(field[[v]])|field[[v]]>=0),paste("Unresolved event sequence",v))
    define(e,"field_units",v,gsub("_"," ",v),"integer","days",
      paste(pair[2],"minus",pair[1],"; NA if either unasked/missing. Pumpkin first flower is female-specific; 50% flowering is not explicitly female-specific. Maturity is colour change in >50% plants. Commercial first harvest can precede maturity."),
      paste("field_units",pair,sep=".",collapse="; "),notes="F14-F15; no imputation or forced common threshold.")
  }
  tlv_assert(all(is.na(field$seed_wt_1000)|field$seed_wt_1000>0),"Invalid 1000-seed mass")
  field$seeds_per_g<-1000/field$seed_wt_1000
  define(e,"field_units","seeds_per_g","Number of seeds per gram implied by 1000-seed mass","double","count/g",
    "1000 / seed_wt_1000 for positive observed mass; missing otherwise. Derived handling proxy, not an independent measurement or viability-adjusted seed rate.","post_harvest.seed_wt_1000; F22-F23")
  add_table(e,"field_units",field,"bed_id","one entry-block-location-season field bed","Core biological descriptors, dates and deterministic event features.")
  e$processing$field_source_map<-bind(source_map)
  # A compact stage presence table includes inapplicable Amaranth Fruit.
  ag<-merge(base["bed_id"],data.frame(stage=stages),by=NULL);observed<-bind(assessment)
  ag$present<-paste(ag$bed_id,ag$stage) %in% paste(observed$bed_id,observed$stage)
  ag$expected<-!(ag$stage=="fruit" & base$species_group[match(ag$bed_id,base$bed_id)]=="Amaranth")
  tlv_assert(identical(ag$present,ag$expected),"Missing or unexpected field-stage submissions")
  define(e,"assessment_coverage","stage","Field assessment stage","character / nominal","","Export stage table; timing of an individual measurement still follows its hint.","Seasonal XLSForms",stages)
  for(v in c("present","expected"))define(e,"assessment_coverage",v,paste(v,"assessment"),"logical","",if(v=="present")"Observed single canonical field-stage submission." else "All five field stages except Amaranth Fruit, which is unasked.","Source presence and XLSForm gates",c(FALSE,TRUE))
  add_table(e,"assessment_coverage",ag,c("bed_id","stage"),"one seasonal bed-stage pair","Coverage including structural stage absence; no analysis estimates.")
}

build_seed_hierarchy <- function(e) {
  ss<-e$tables$seed_samples;outer<-e$tables$seed_bearing_unit_samples
  vars<-e$sample_vars$seed;table<-"seed_fruit_summary"
  # Use the outer sample as the identity in ALL seasons, even though S1 has
  # no child seed rows. Never fabricate seed-level rows for those values.
  fruit_ids<-unique(c(ss$parent_fruit_id,outer$sample_id[outer$season==1&outer$species_group=="Pumpkin"]))
  pieces<-list()
  for(fid in fruit_ids) {
    j<-match(fid,outer$sample_id);tlv_assert(!is.na(j),"Seed fruit missing outer parent")
    z<-outer[j,KEYS,drop=FALSE];z$parent_fruit_id<-fid;z$measurement_basis<-if(z$season==1)"direct_value_per_sampled_fruit" else "individual_seeds_within_sampled_fruit"
    if(z$season==1) {
      link<-e$sample_links$seed_bearing_unit;link<-link[link$sample_id==fid,,drop=FALSE]
      r<-e$raw$S1$pod_frt_slq_seed_details
      r<-r[r$rowuuid==link$source_row_uuid,,drop=FALSE]
      tlv_assert(nrow(r)==1,"S1 seed fruit identity is ambiguous")
      val<-c(seed_length_cm=num(r$frt_sample_seed_length_mm),seed_width_cm=num(r$frt_sample_seed_width_mm))
      val<-c(val,seed_length_width_ratio=if(val[2]>0)unname(val[1]/val[2]) else NA,
        seed_rectangle_proxy_cm2=unname(prod(val)))
      for(v in vars) {
        z[[paste0(v,"_n_valid")]]<-NA_integer_
        for(stat in setdiff(names(numeric_summary(numeric())),"n_valid"))z[[paste(v,stat,sep="_")]]<-if(stat=="mean")unname(val[v]) else NA_real_
      }
    } else {
      ix<-which(ss$parent_fruit_id==fid)
      for(v in vars) {st<-numeric_summary(ss[[v]][ix]);for(n in names(st))z[[paste(v,n,sep="_")]]<-if(n=="n_valid")as.integer(st[[n]]) else st[[n]]}
    }
    pieces[[length(pieces)+1L]]<-z
  }
  summary_definitions(e,table,"seed_samples",vars,"observed seeds within one sampled fruit, S2/S3 only")
  for(v in vars)for(stat in names(numeric_summary(numeric()))) {
    key<-paste(table,paste(v,stat,sep="_"),sep="::")
    e$definitions[[key]]$logic<-paste(e$definitions[[key]]$logic,
      "S1 has a direct reported dimension per fruit only: mean holds that value; n_valid and all dispersion/order summaries are NA, with no invented within-fruit sample size. S1 ratio/product use the paired direct fruit-level dimensions, not an individual-seed distribution.")
    e$definitions[[key]]$source<-paste(e$definitions[[key]]$source,"S1 pod_frt_slq_seed_details.frt_sample_seed_length_mm/frt_sample_seed_width_mm (cm); D06")
  }
  add_table(e,table,bind(pieces),"parent_fruit_id","one sampled Pumpkin fruit with seed-dimension information","S1 direct values and later nested-seed summaries without invented S1 variance.")
  sf<-e$tables[[table]];pieces<-list();bt<-"seed_summary"
  for(ix in split(seq_len(nrow(sf)),sf$bed_id)) {
    z<-sf[ix[1],KEYS,drop=FALSE];z$measurement_basis<-if(z$season==1)"equal_fruit_weight_direct_S1_values" else "equal_fruit_weight_of_within_fruit_means"
    for(v in vars) {
      st<-numeric_summary(sf[[paste0(v,"_mean")]][ix])
      for(n in names(st))z[[paste(v,n,sep="_")]]<-if(n=="n_valid")as.integer(st[[n]]) else st[[n]]
    };pieces[[length(pieces)+1L]]<-z
  }
  summary_definitions(e,bt,"seed_samples",vars,"one mean/direct dimension per sampled fruit, equal fruit weighting")
  for(v in vars)for(stat in names(numeric_summary(numeric()))) {
    key<-paste(bt,paste(v,stat,sep="_"),sep="::")
    e$definitions[[key]]$logic<-paste(e$definitions[[key]]$logic,"n_valid counts fruits, not seeds; SD/IQR describe between-fruit values, not within-fruit seed dispersion. Seed ratios in S1 use paired direct fruit-level values; later ratios average individual ratios within fruit before equal fruit weighting.")
    e$definitions[[key]]$source<-paste0("seed_fruit_summary.",v,"_mean")
  }
  add_table(e,bt,bind(pieces),"bed_id","one seasonal Pumpkin bed","Comparable equal-fruit-weighted seed point summaries; retain season-specific measurement basis.")
}

add_direct_s1 <- function(e) {
  # Harmonize only approved S1 aggregate blocks; n and sample dispersion stay NA.
  for(spec in list(list(entity="stalk",table="inflorescence",fields=c(stalk_length="stalk_length_cm")),
    list(entity="plant_reproductive",table="fruit",fields=c(no_of_laterals="laterals_per_plant",main_vine_length="main_vine_length_cm")))) {
    t<-paste0(spec$entity,"_summary");x<-e$tables[[t]];source<-attach_meta(e,"S1",spec$table)
    rows<-list()
    for(i in seq_len(nrow(source))) {
      r<-source[i,,drop=FALSE];values<-list()
      for(f in names(spec$fields)) {
        ok<-eligible(e,"S1",spec$table,f,r);if(ok&&!is.na(r[[f]]))values[[spec$fields[[f]]]]<-num(r[[f]],name=f)
      }
      if(!length(values))next
      j<-match(r$bed_id,x$bed_id)
      if(is.na(j)) {z<-x[NA_integer_,,drop=FALSE];z[KEYS]<-r[KEYS];rows[[length(rows)+1L]]<-z;j<-NA_integer_}
      for(v in names(values)) {
        if(is.na(j))rows[[length(rows)]][[paste0(v,"_mean")]]<-values[[v]] else x[[paste0(v,"_mean")]][j]<-values[[v]]
        for(stat in names(numeric_summary(numeric()))) {
          k<-paste(t,paste(v,stat,sep="_"),sep="::")
          e$definitions[[k]]$logic<-paste(e$definitions[[k]]$logic,
            "For the direct S1 block, mean is the source aggregate value; n_valid and all other summaries remain NA. Source is not a synthetic one-plant sample.")
          e$definitions[[k]]$source<-paste(e$definitions[[k]]$source,paste0("S1 ",spec$table,".",names(spec$fields)[match(v,spec$fields)]))
        }
      }
    }
    x<-bind(c(list(x),rows));x$measurement_basis<-ifelse(x$season==1&spec$entity=="stalk","direct_S1_aggregate",
      ifelse(x$season==1&x$species_group=="Pumpkin"&spec$entity=="plant_reproductive","S1_direct_architecture_plus_repeated_reproductive_count","repeated_samples"))
    # Avoid repeating the same note once per direct source row.
    for(k in grep(paste0("^",t,"::"),names(e$definitions),value=TRUE)) {
      z<-e$definitions[[k]];z$logic<-paste(unique(strsplit(z$logic," For the direct S1 block,",fixed=TRUE)[[1]])[1],
        if(grepl("For the direct S1 block",z$logic,fixed=TRUE))"For the direct S1 block, mean is the reported aggregate; n_valid and other summaries are NA." else "")
      z$source<-paste(unique(strsplit(z$source," S1 ",fixed=TRUE)[[1]])[1],if(grepl(" S1 ",z$source,fixed=TRUE))paste0("; S1 ",spec$table," direct fields") else "")
      e$definitions[[k]]<-z
    }
    add_table(e,t,x,"bed_id",e$table_info[[t]]$grain,e$table_info[[t]]$purpose)
  }
}

compare_source_calculations <- function(e) {
  map<-list(leaf_length_cm=c("leaf_summary","leaf_length_cm_mean"),leaf_width_cm=c("leaf_summary","leaf_width_cm_mean"),
    stalk_length=c("stalk_summary","stalk_length_cm_mean"),fruit_slq_length_cm=c("fruit_slq_summary","fruit_slq_length_cm_mean"),
    fruit_slq_width_cm=c("fruit_slq_summary","fruit_slq_width_cm_mean"),fruit_slq_weight_g=c("fruit_slq_summary","fruit_slq_mass_g_mean"),
    pod_length_cm=c("pod_summary","pod_length_cm_mean"),pod_width_mm=c("pod_summary","pod_width_cm_mean"),
    peduncle_pods=c("peduncle_summary","pods_per_peduncle_mean"),plant_pod_frts=c("plant_reproductive_summary","reproductive_units_per_plant_mean"),
    no_of_laterals=c("plant_reproductive_summary","laterals_per_plant_mean"),main_vine_length=c("plant_reproductive_summary","main_vine_length_cm_mean"),
    plant_height_cm=c("plant_summary","plant_height_cm_mean"),plant_width_cm=c("plant_summary","plant_breadth_cm_mean"),
    plant_branching_cm=c("plant_summary","primary_branches_per_plant_mean"),fruit_length_cm=c("seed_bearing_unit_summary","fruit_length_cm_mean"),
    fruit_width_cm=c("seed_bearing_unit_summary","fruit_width_cm_mean"),fruit_weight_g=c("seed_bearing_unit_summary","fruit_mass_g_mean"),
    pod_frt_slq_seeds=c("seed_bearing_unit_summary","seeds_per_reproductive_unit_mean"),frt_seed_length_mm=c("seed_summary","seed_length_cm_mean"),
    frt_seed_width_mm=c("seed_summary","seed_width_cm_mean"))
  out<-list()
  for(s in names(INPUTS))for(v in names(map)) {
    q<-e$roles[[s]][[v]];if(is.null(q)||q$type!="calculate")next
    x<-attach_meta(e,s,q$table);dest<-e$tables[[map[[v]][1]]]
    if(!v %in% names(x))next
    clean<-dest[[map[[v]][2]]][match(x$bed_id,dest$bed_id)]
    raw<-num(x[[v]],name=paste(s,v));ok<-!is.na(clean)
    status<-ifelse(!ok,"outside_measured_domain",ifelse(is.na(raw),"source_summary_missing",
      ifelse(abs(raw-clean)<=.005000001,"agrees_at_source_precision","recomputed_difference")))
    out[[length(out)+1L]]<-data.frame(season=x$season,source_table=q$table,survey_id=x$survey_id,source_row_uuid=x$rowuuid,
      field=v,stored=raw,recomputed=clean,status=status,stringsAsFactors=FALSE)
  }
  z<-bind(out);z$difference<-z$recomputed-z$stored;e$processing$calculated_comparisons<-z
  e$processing$germination_calculated_comparisons<-e$comparisons$germination
}

build_choice_availability <- function(e) {
  questions<-unique(unlist(lapply(e$roles,function(rr)names(Filter(function(q)grepl("^select_(one|multiple) ",q$type)&&q$name!="stage",rr)))))
  rows<-list()
  for(v in questions) {
    universe<-unique(unlist(lapply(names(INPUTS),function(s) {q<-e$roles[[s]][[v]];if(is.null(q))character() else options_for(e,s,q)$label})))
    for(s in names(INPUTS))for(sp in unique(e$entries$species_group)) {
      q<-e$roles[[s]][[v]];if(is.null(q))next
      m<-e$meta[[s]];p<-e$raw[[s]][[q$table]];sid<-m$survey_id[m$crop_species==sp&m$survey_id %in% p$survey_id][1]
      # An entirely inapplicable stage has no representative submission.
      if(is.na(sid))app<-FALSE else {
        r<-attach_meta(e,s,q$table);r<-r[match(sid,r$survey_id),,drop=FALSE]
        app<-eligible(e,s,q$table,v,r)
      }
      offered<-options_for(e,s,q,sp)$label
      rows[[length(rows)+1L]]<-data.frame(season=match(s,names(INPUTS)),species_group=sp,question=v,
        option=universe,question_applicable=app,offered=app&universe %in% offered,stringsAsFactors=FALSE)
    }
  }
  x<-bind(rows)
  for(v in setdiff(names(x),c("season","species_group")))define(e,"choice_availability",v,gsub("_"," ",v),
    if(is.logical(x[[v]]))"logical" else "character / nominal","",
    switch(v,question="Exact descriptor question name.",option="Union of complete permitted labels across all three seasonal forms, including unobserved options.",
      question_applicable="Question domain under seasonal stage/species gates; current controls verified against matching submissions.",
      offered="Question applicable AND option available under that seasonal species filter. FALSE is not evidence the option was absent biologically."),
    "Seasonal XLSForm survey, choices and species filters; F33",if(is.logical(x[[v]]))c(FALSE,TRUE) else unique(x[[v]]))
  add_table(e,"choice_availability",x,c("season","species_group","question","option"),"one seasonal species-question-option combination","Choice expansion is not a biological trend; preserves complete offered vocabularies.")
}

build_trace_and_coverage <- function(e) {
  # Preserve exact Other text in a clean linked table if present. Current input
  # has no selected Other responses; an empty typed table is intentional.
  other<-list()
  for(s in names(INPUTS))for(v in c("os_growth_habit","os_leaf_shape","os_fruit_shape","os_flesh_texture")) {
    q<-e$roles[[s]][[v]];x<-attach_meta(e,s,q$table);ix<-which(!is.na(x[[v]])&x[[v]]!="")
    if(length(ix))other[[length(other)+1L]]<-data.frame(bed_id=x$bed_id[ix],question=v,specification=x[[v]][ix])
  }
  o<-if(length(other))bind(other) else data.frame(bed_id=character(),question=character(),specification=character())
  define(e,"other_specifications","question","Other-specification source question","character / nominal","","Preserve exact source text and its source trigger; no invented category merger.","Seasonal XLSForms; D06",c("os_growth_habit","os_leaf_shape","os_fruit_shape","os_flesh_texture"))
  define(e,"other_specifications","specification","Exact entered Other description","character","","Unrestricted original text. No current nonblank specifications; specification blanks are classified in field_question_status. Future novel descriptions require review before scientific recoding.","Matching field-stage text questions; F08")
  add_table(e,"other_specifications",o,c("bed_id","question"),"one nonblank Other specification","Exact text only, no fabricated observations.")
  # Low-volume evidence availability belongs in metadata, not constant columns
  # copied into every bed and sample.
  e$processing$context_availability<-list(
    entry_identity="39 source entries and labels available; no new taxonomy/spelling corrections.",
    origin_and_entry_type="No standardized provenance/type fields inferred from names; consult source register before any grouping.",
    seed_history="Regeneration across seasons documented; physical seed-lot IDs and same-lot incoming/harvested linkage unavailable.",
    environment="Two named sites and three seasons; no measured weather/soil covariates inferred.",
    sampling="Seasonal beds shared across field stages; sampled organs/plants have no cross-stage physical identity.")
  inventory<-list()
  for(s in names(INPUTS))for(q in e$roles[[s]]) {
    disposition<-if(q$type=="geopoint")"restricted_source_coordinates_not_analytical" else if(q$name %in% c("plot","crop_species","crop_variety","crop_variety_rep"))"controlled_key" else
      if(q$name=="survey_id")"restricted_source_join" else if(q$name=="stage")"assessment_coverage" else
      if(q$table %in% c("germination","germination_details"))"germination_tables_or_restricted_calculation_comparison" else
      if(q$type=="calculate")"restricted_calculation_comparison_or_repeat_locator" else
      if(q$table=="maintable")"restricted_administrative_metadata_not_analytical" else
      if(grepl("^os_",q$name))"other_specifications_and_question_status" else
      if(q$name %in% names(e$tables$field_units))"field_units_and_question_status" else
      if(grepl("^select_multiple ",q$type))"categorical_answers_and_selections" else
      if(q$name %in% unlist(lapply(sample_specs(),function(z)c(names(z$vars),z$position,z$counter))))"sample_tables_summaries_and_restricted_count_check" else
      if(q$name %in% c("stalk_length","no_of_laterals","main_vine_length","frt_sample_seed_length_mm","frt_sample_seed_width_mm"))"direct_S1_harmonized_summary" else "UNMAPPED"
    inventory[[length(inventory)+1L]]<-data.frame(season=match(s,names(INPUTS)),question=q$name,type=q$type,source_table=q$table,
      source_excel_row=q$excel_row,disposition=disposition)
  }
  inv<-bind(inventory);tlv_assert(!any(inv$disposition=="UNMAPPED"),paste("Unmapped form roles",paste(inv$question[inv$disposition=="UNMAPPED"],collapse=", ")))
  e$processing$question_inventory<-inv;e$processing$full_question_roles<-e$roles
  e$processing$empty_xml_cells<-lapply(e$raw,function(x)attr(x,"xml_empty_cells_restored"))
  # This is a build coverage register, not fitted analyses or a second audit.
  core<-sprintf("F%02d",1:33);g<-sprintf("G%02d",1:12);families<-c(core,g)
  defer<-c("F09","F25","F26","F27","F28","F29","F30","F31","F32","G09","G11")
  destination<-c(F01="entries; field_units; stable relational keys",F02="field_question_status; assessment_coverage; valid sample counts",
    F03="Overview context availability; restricted source metadata",F04="*_summary n_valid; restricted repeat_counts",
    F05="restricted calculated_comparisons; source comparisons",F06="field_units; categorical_answers; complete choice metadata",
    F07="categorical_selections; categorical_answers; choice_availability",F08="other_specifications; source-control limitation",
    F09="Analysis-stage descriptor distributions/agreement with comparable option support",
    F10="*_summary; seed_fruit_summary",F11="Paired sample ratios; summary means of ratios",F12="Explicit paired rectangular proxies; never calibrated area",
    F13="field_units event dates and DAS",F14="field_units named event differences",F15="field_units harvest timing/span",
    F16="stalk_samples; stalk_summary; recorded inflorescence descriptors",F17="plant_samples; plant_reproductive_samples; S1 direct architecture",
    F18="seed_bearing_unit_samples/summary",F19="peduncle and plant_reproductive samples/summaries",
    F20="seed_fruit_summary; seed_summary equal-fruit weighting",F21="S2/S3 within-fruit summaries; S1 unavailable",
    F22="field_units.seed_wt_1000",F23="field_units.seeds_per_g; paired seeds_per_kg_fruit",
    F24="assessment_coverage and dictionary table coverage; adjusted environmental summaries deferred",
    F25="Analysis-stage model-adjusted estimates",F26="Analysis-stage stability",F27="Analysis-stage rankings/uncertainty",
    F28="Analysis-stage variance components",F29="Analysis-stage associations",F30="Analysis-stage distances/ordination",
    F31="Analysis-stage clustering/profiles",F32="Analysis-stage descriptor usefulness",F33="choice_availability; source roles; S1 measurement_basis",
    G01="germination_batches; batch provenance",G02="germination_days increments",G03="Declared/curve first and last days with disagreement flags",
    G04="Final recorded fraction and seeds-sown denominator",G05="All-sown threshold intervals and reach status",G06="Conditional recorded MGT",
    G07="Conditional recorded-germinant quantile intervals",G08="Recorded interval risk sets/fractions",
    G09="Deferred: no prespecified informative common observation horizon; global day 3 not adopted",G10="Conditional synchrony and daily-bin entropy",
    G11="Deferred conditional curve fitting and sensitivity at analysis gate",G12="Observed positive-event span; declared span preserved")
  e$processing$feature_coverage<-data.frame(family=families,status=ifelse(families %in% defer,"deferred_to_analysis", "implemented_deterministic_or_metadata"),
    destination=unname(destination[families]),stringsAsFactors=FALSE)
  tlv_assert(!anyNA(e$processing$feature_coverage$destination),"Incomplete feature register")
  e$processing$assumptions<-c("No scientific source-value correction except the exact D04 row exclusion.",
    "Missing source numeric cells stay missing; empty shared-string cells restored from their XML coordinates, not from a text replacement rule.",
    "No imputation, scale standardization, model fitting, category collapse or extreme-value removal.",
    "Type-7 quartiles; n=1 dispersion/order summaries undefined; direct S1 aggregate values have unknown sample n.",
    "Zero cumulative baseline at sowing; right-endpoint MGT; threshold intervals retain recorded support.",
    "Equal fruit weighting for bed-level seed means; no invented S1 within-fruit dispersion.",
    "Complete source fingerprints govern already-applied backend corrections, which are not re-applied.")
}

validate_build <- function(e) {
  tb<-e$tables;f<-tb$field_units;b<-tb$germination_batches
  tlv_assert(nrow(f)==702&&nrow(b)==234&&nrow(tb$entries)==39,"Core counts failed")
  tlv_assert(all(table(f$batch_id)==3),"Germination-to-field hierarchy failed")
  for(t in names(tb)) {
    x<-tb[[t]]
    for(k in c("bed_id","batch_id","entry_id","parent_fruit_id"))if(k %in% names(x)) {
      parent<-switch(k,bed_id=f$bed_id,batch_id=b$batch_id,entry_id=tb$entries$entry_id,parent_fruit_id=tb$seed_bearing_unit_samples$sample_id)
      tlv_assert(!anyNA(x[[k]])&&all(x[[k]] %in% parent),paste("Invalid clean foreign key",t,k))
    }
    for(v in names(x))if(is.numeric(x[[v]]))tlv_assert(all(is.na(x[[v]])|is.finite(x[[v]])),paste("Nonfinite clean value",t,v))
  }
  tlv_assert(nrow(tb$leaf_samples)==7020&&all(tb$leaf_summary$leaf_length_cm_n_valid==10),"Leaf exclusion/count validation failed")
  target<-e$processing$excluded_leaf$bed_id;j<-match(target,tb$leaf_summary$bed_id)
  tlv_assert(abs(tb$leaf_summary$leaf_length_cm_mean[j]-7.78)<1e-10&&abs(tb$leaf_summary$leaf_width_cm_mean[j]-2.59)<1e-10,"D04 clean means failed")
  mapping<-e$processing$germination_submission_map
  tlv_assert(nrow(mapping)==246&&sum(!mapping$selected)==12,"Deduplication mapping failed")
  j<-which(b$season==1&b$entry_name=="Livokoi"&b$location=="Essunza")
  tlv_assert(length(j)==1&&b$first_day_declared[j]==2&&b$first_positive_curve_day[j]==3&&b$first_day_disagrees[j],"Approved timing rule failed")
  tlv_assert(sum(b$first_day_disagrees)==1&&sum(b$last_day_disagrees)==0,"Unexpected timing discrepancy")
  tlv_assert(sum(b$t50_sown_status=="reached")==207&&sum(b$t90_sown_status=="reached")==78,"Threshold validation failed")
  tlv_assert(e$processing$categorical_validation$all_valid_answers==5562&&nrow(tb$categorical_answers)==1926&&sum(!is.na(tb$categorical_selections$selected))==9870,"Categorical coverage failed")
  tlv_assert(nrow(tb$other_specifications)==0,"New Other specifications need source review")
  st<-tb$field_question_status;si<-match(st$bed_id,f$bed_id)
  tlv_assert(all(st$status[st$question=="inflorescence_stalk_sample"&f$season[si]==1]=="question_not_in_season_form"),"S1 absent question misclassified")
  tlv_assert(all(st$status[st$question=="stalk_length"&f$season[si]>1]=="source_calculated_field"),"Later generated stalk field misclassified")
  tlv_assert(all(st$status[st$question=="os_flesh_texture"&f$species_group[si]=="Pumpkin"]=="source_control_limitation"),"Pumpkin source-control limitation missing")
  tlv_assert(!any(st$status=="source_control_limitation"&f$species_group[si]!="Pumpkin"),"Source-control limitation assigned to unrelated crops")
  # Every current sample has a valid observed number for each asked measure;
  # structural NAs remain where widths/masses were not asked.
  tlv_assert(all(e$processing$repeat_counts$declared==e$processing$repeat_counts$clean_rows),"Unresolved sample denominators")
  # Retained confirmed extremes are checked by UUID as well as source hash.
  for(z in list(c("S2","plant_pod_frt_details","f70adf5e-5831-42fd-a401-dab18a31ce27"),
    c("S3","fruit_slq_details","2a9f5cce-5cd0-4c24-8a9c-842c119d499a"),
    c("S3","plant_pod_frt_details","20147861-65c1-43ef-93c6-d977c8becf21"),
    c("S3","plant_pod_frt_details","0ad50564-e92f-414d-a811-832f0fa1ea68"))) {
    link<-e$processing$sample_source_map
    ix<-which(link$season==match(z[1],names(INPUTS))&link$source_row_uuid==z[3])
    tlv_assert(length(ix)==1&&!link$excluded[ix],paste("Confirmed extreme not retained",z[3]))
  }
  e$processing$validation<-list(core_counts=TRUE,keys_and_joins=TRUE,exact_exclusion=TRUE,canonical_batches=TRUE,
    timing_rule=TRUE,thresholds=TRUE,choices=TRUE,denominators=TRUE,confirmed_extremes=TRUE,
    raw_audit_baseline="Completed audit unchanged: 22 stale calculations; two denominator conflicts associated with the one excluded leaf row.",
    clean_comparison_differences=sum(e$processing$calculated_comparisons$status=="recomputed_difference"))
  invisible(TRUE)
}

source(file.path(TLV_ROOT, "scripts/03-harmonise/dictionary_metadata.R"), local = TRUE)

dictionary_objects <- function(e) {
  tlv_assert(length(e$definitions) > 0L, "Dictionary definitions are absent")
  actual <- unlist(lapply(names(e$tables), function(t) paste(t, names(e$tables[[t]]), sep = "::")))
  tlv_assert(setequal(names(e$definitions), actual), "Dictionary coverage/orphan check failed")
  inventory <- public_inventory(e)
  sheets <- excel_sheet_names(inventory$Table)
  keys <- key_entries()
  germination <- germination_entries()
  durations <- duration_entries()
  records <- list()
  for (table in inventory$Table) {
    for (variable in names(e$tables[[table]])) {
      x <- e$tables[[table]][[variable]]
      internal <- e$definitions[[paste(table, variable, sep = "::")]]
      declared <- sub(" / .*$", "", internal$type)
      expected <- c(Date = "Date", integer = "Integer", double = "Decimal", logical = "Boolean", character = "Text")
      type <- public_type(x)
      tlv_assert(identical(type, unname(expected[declared])), paste("Dictionary type mismatch", table, variable))
      entry <- public_entry(e, table, variable, keys, germination, durations)
      choices <- entry$choices
      if (is.null(choices) && nzchar(internal$choices)) choices <- jsonlite::fromJSON(internal$choices)
      if (!is.null(choices)) {
        tlv_assert(is.atomic(choices) && !anyDuplicated(choices), paste("Invalid choice vocabulary", table, variable))
        if (variable == "selection_set") {
          selected <- unlist(lapply(x[!is.na(x)], jsonlite::fromJSON), use.names = FALSE)
          tlv_assert(all(selected %in% choices), "Selected labels outside dictionary choices")
        } else {
          tlv_assert(all(is.na(x) | x %in% choices), paste("Value outside dictionary choices", table, variable))
        }
      }
      unit <- switch(internal$unit, "cm^2 (rectangular proxy)" = "cm²",
        "count/kg whole sampled fruit" = "seeds/kg fruit", "count/g" = "seeds/g",
        "g / 1000 seeds" = "g per 1,000 seeds", internal$unit)
      tlv_assert(nzchar(entry$description) && nzchar(entry$source), paste("Incomplete reader definition", table, variable))
      records[[length(records) + 1L]] <- list(table = table, sheet = sheets[[table]], variable = variable,
        description = entry$description, type = type, unit = unit,
        choices = if (is.null(choices)) NULL else I(choices),
        logic = entry$logic, source = entry$source, notes = entry$notes)
    }
  }
  variables <- bind(lapply(records, function(record) {
    record$table <- NULL
    record$source <- NULL
    for (field in c("description", "logic", "notes")) {
      record[[field]] <- use_excel_sheet_names(record[[field]], sheets)
    }
    record$choices <- if (is.null(record$choices)) "" else json_array(as.vector(record$choices))
    as.data.frame(record, stringsAsFactors = FALSE)
  }))
  tlv_assert(nrow(variables) == length(actual), "Incomplete public dictionary")
  tlv_assert(all(vapply(variables, function(column) all(nchar(column) <= 32767), logical(1))), "Dictionary cell exceeds Excel text limit")
  tlv_assert(!any(grepl("${", variables$logic, fixed = TRUE)), "Untranslated XLSForm expression in public logic")
  title <- dataset_title(e$root)
  overview <- public_overview(title)
  inventory$Table <- unname(sheets[inventory$Table])
  names(inventory)[names(inventory) == "Table"] <- "Sheet"
  inventory$Relationships <- use_excel_sheet_names(inventory$Relationships, sheets)
  inventory$Contents <- use_excel_sheet_names(inventory$Contents, sheets)
  list(variables = variables, overview = overview, inventory = inventory, sheets = sheets,
    json = list(title = title, dictionary_version = "3.0.0", data_schema_version = "1.0.0",
      overview = unname(as.list(overview)), excel_sheet_names = as.list(sheets), tables = inventory, variables = records))
}

wrapped_heights <- function(x, widths, minimum = 30) {
  vapply(seq_len(nrow(x)), function(i) {
    cells <- as.character(x[i, ])
    lines <- mapply(function(cell, width) {
      if (!nzchar(cell)) return(1L)
      sum(vapply(strsplit(cell, "\\n")[[1L]], function(paragraph) {
        max(1L, length(strwrap(paragraph, width = max(10L, floor(width * 0.88)))))
      }, integer(1)))
    }, cells, widths)
    min(400, max(minimum, 14 * max(lines) + 10))
  }, numeric(1))
}

write_dictionary <- function(dictionary, path) {
  overview <- "Overview"
  details <- "Data Dictionary"
  wb <- openxlsx2::wb_workbook(title = dictionary$json$title)
  wb <- openxlsx2::wb_add_worksheet(wb, overview, grid_lines = FALSE, zoom = 85)
  labels <- c("Study scope", "Field measurements", "Germination records", "Navigating the dataset",
    "Dates and missing values", "Response choices", "How sheets relate to the XLSForm")
  narrative <- dictionary$overview
  wb <- openxlsx2::wb_add_data(wb, overview, narrative[1L], start_row = 1, col_names = FALSE)
  wb <- openxlsx2::wb_merge_cells(wb, overview, dims = "A1:G1")
  wb <- openxlsx2::wb_add_fill(wb, overview, dims = "A1:G1", color = openxlsx2::wb_color(hex = "173847"))
  wb <- openxlsx2::wb_add_font(wb, overview, dims = "A1:G1", color = openxlsx2::wb_color(hex = "FFFFFF"), bold = TRUE, size = 16)
  wb <- openxlsx2::wb_add_cell_style(wb, overview, dims = "A1:G1", wrap_text = TRUE, vertical = "center")
  wb <- openxlsx2::wb_set_row_heights(wb, overview, rows = 1, heights = 46)
  for (i in seq_along(labels)) {
    row <- i + 2L
    wb <- openxlsx2::wb_add_data(wb, overview, matrix(c(labels[i], narrative[i + 1L]), nrow = 1), start_row = row, col_names = FALSE)
    wb <- openxlsx2::wb_merge_cells(wb, overview, dims = paste0("B", row, ":G", row))
  }
  wb <- openxlsx2::wb_add_cell_style(wb, overview, dims = "A3:G9", wrap_text = TRUE, vertical = "center")
  wb <- openxlsx2::wb_add_fill(wb, overview, dims = "A3:A9", color = openxlsx2::wb_color(hex = "E5F0F2"))
  wb <- openxlsx2::wb_add_font(wb, overview, dims = "A3:A9", bold = TRUE, color = openxlsx2::wb_color(hex = "173847"))
  wb <- openxlsx2::wb_set_row_heights(wb, overview, rows = 3:9, heights = 34)
  wb <- openxlsx2::wb_add_data(wb, overview, "Excel sheet guide", start_row = 11, col_names = FALSE)
  wb <- openxlsx2::wb_add_font(wb, overview, dims = "A11", bold = TRUE, size = 13)
  overview_widths <- c(26, 33, 37, 12, 34, 51, 57)
  wb <- openxlsx2::wb_add_data_table(wb, overview, dictionary$inventory, start_row = 12,
    table_style = "TableStyleMedium2", with_filter = TRUE)
  wb <- openxlsx2::wb_set_col_widths(wb, overview, cols = 1:7, widths = overview_widths)
  wb <- openxlsx2::wb_add_cell_style(wb, overview, dims = paste0("A13:G", nrow(dictionary$inventory) + 12L), wrap_text = TRUE, vertical = "top")
  wb <- openxlsx2::wb_set_row_heights(wb, overview, rows = seq_len(nrow(dictionary$inventory)) + 12L,
    heights = wrapped_heights(dictionary$inventory, overview_widths))

  variables <- dictionary$variables
  names(variables) <- c("Sheet", "Variable", "Description", "Type", "Unit", "Choices", "Logic", "Notes")
  wb <- openxlsx2::wb_add_worksheet(wb, details, grid_lines = FALSE, zoom = 80)
  wb <- openxlsx2::wb_add_data_table(wb, details, variables, table_style = "TableStyleMedium2", with_filter = TRUE)
  widths <- c(30, 43, 52, 16, 22, 51, 76, 58)
  wb <- openxlsx2::wb_set_col_widths(wb, details, cols = seq_along(widths), widths = widths)
  wb <- openxlsx2::wb_freeze_pane(wb, details, first_active_row = 2, first_active_col = 3)
  wb <- openxlsx2::wb_add_cell_style(wb, details, dims = paste0("A2:H", nrow(variables) + 1L), wrap_text = TRUE, vertical = "top")
  wb <- openxlsx2::wb_set_row_heights(wb, details, rows = seq_len(nrow(variables)) + 1L, heights = wrapped_heights(variables, widths))
  wb <- openxlsx2::wb_set_row_heights(wb, details, rows = 1, heights = 27)
  openxlsx2::wb_save(wb, path, overwrite = FALSE)
  tlv_assert(identical(readxl::excel_sheets(path), c(overview, details)), "Dictionary sheets failed")
  check <- as.data.frame(readxl::read_excel(path, sheet = details, col_types = "text", na = "", trim_ws = FALSE))
  for (v in names(check)) check[[v]][is.na(check[[v]])] <- ""
  tlv_assert(identical(check, variables), "Dictionary workbook round-trip failed")
  index <- readxl::read_excel(path, sheet = overview, skip = 11)
  tlv_assert(identical(as.data.frame(index), dictionary$inventory), "Table guide workbook round-trip failed")
}

write_clean_workbook <- function(tables, sheets, path, title = dataset_title()) {
  wb <- openxlsx2::wb_workbook(title = title)
  for (table in names(sheets)) {
    sheet <- sheets[[table]]
    data <- tables[[table]]
    tlv_assert(nrow(data) < 1048576L && ncol(data) <= 16384L, paste("Excel capacity exceeded for", sheet))
    wb <- openxlsx2::wb_add_worksheet(wb, sheet, grid_lines = FALSE, zoom = 90)
    if (nrow(data)) {
      wb <- openxlsx2::wb_add_data_table(wb, sheet, data, table_style = "TableStyleMedium2", na = NULL)
    } else {
      wb <- openxlsx2::wb_add_data(wb, sheet, matrix(names(data), nrow = 1L), col_names = FALSE)
    }
    widths <- vapply(names(data), function(variable) {
      values <- data[[variable]]
      sample_width <- if (is.character(values)) max(0L, nchar(head(values[!is.na(values)], 50L))) else 0L
      min(40L, max(13L, nchar(variable) + 3L, sample_width + 2L))
    }, numeric(1))
    wb <- openxlsx2::wb_set_col_widths(wb, sheet, cols = seq_along(widths), widths = widths)
    wb <- openxlsx2::wb_freeze_pane(wb, sheet, first_active_row = 2)
    wb <- openxlsx2::wb_add_cell_style(wb, sheet, dims = openxlsx2::wb_dims(rows = 1, cols = seq_along(widths)),
      wrap_text = TRUE, vertical = "center")
    wb <- openxlsx2::wb_set_row_heights(wb, sheet, rows = 1, heights = 30)
  }
  openxlsx2::wb_save(wb, path, overwrite = FALSE)
  tlv_assert(identical(readxl::excel_sheets(path), unname(sheets)), "Clean workbook sheet order differs from the dictionary")
  excel_types <- c(Date = "date", Integer = "numeric", Decimal = "numeric", Boolean = "logical", Text = "text")
  for (table in names(sheets)) {
    original <- tables[[table]]
    actual <- readxl::read_excel(path, sheet = sheets[[table]], trim_ws = FALSE,
      col_types = unname(excel_types[vapply(original, public_type, "")]))
    tlv_assert(identical(dim(original), dim(actual)) && identical(names(original), names(actual)),
      paste("Workbook dimensions or headers differ for", sheets[[table]]))
    for (variable in names(original)) {
      x <- original[[variable]]
      y <- actual[[variable]]
      tlv_assert(identical(is.na(x), is.na(y)), paste("Workbook missingness differs for", sheets[[table]], variable))
      if (inherits(x, "Date")) y <- as.Date(y, tz = "UTC")
      present <- !is.na(x)
      if (is.double(x) && !inherits(x, "Date")) {
        # Excel stores decimal values at finite spreadsheet precision.
        a <- x[present]
        b <- y[present]
        same <- all(abs(a - b) <= 1e-14 * pmax(abs(a), abs(b)))
      } else {
        same <- all(x[present] == y[present])
      }
      tlv_assert(same, paste("Workbook values differ for", sheets[[table]], variable))
    }
  }
  invisible(TRUE)
}

install_artifacts <- function(staged,destinations,backup_dir,rename_file=file.rename) {
  dir.create(backup_dir,showWarnings=FALSE)
  backups<-file.path(backup_dir,basename(destinations))
  old<-file.exists(destinations);installed<-logical(length(destinations));moved<-logical(length(destinations));done<-FALSE
  on.exit(if(!done) {
    for(i in which(installed))unlink(destinations[i])
    restored<-vapply(which(moved),function(i)rename_file(backups[i],destinations[i]),logical(1))
    if(!all(restored)) {
      writeLines("Some prior artifacts could not be restored automatically. Keep this directory and close file locks before recovery.",file.path(backup_dir,"RECOVERY_REQUIRED"))
      warning("Prior artifacts retained for recovery at ",backup_dir,call.=FALSE)
    }
  },add=TRUE)
  for(i in seq_along(destinations)) {
    if(old[i]) {tlv_assert(rename_file(destinations[i],backups[i]),paste("Cannot back up existing output",basename(destinations[i])));moved[i]<-TRUE}
    tlv_assert(rename_file(staged[i],destinations[i]),paste("Cannot install candidate output",basename(destinations[i])));installed[i]<-TRUE
  }
  done<-TRUE;invisible(TRUE)
}

publish_candidate <- function(e,dictionary) {
  # Build and verify all artifacts outside tracked source folders. Existing
  # outputs are backed up and restored if any installation step fails.
  stage<-tempfile("tlv-build-");dir.create(stage)
  on.exit(if(!file.exists(file.path(stage,"previous/RECOVERY_REQUIRED")))unlink(stage,recursive=TRUE),add=TRUE)
  relative<-file.path("outputs/clean-candidate",c("tlv_analysis_ready.rds","tlv_analysis_ready.xlsx","tlv_processing_record.rds",
    "tlv_dictionary.xlsx","tlv_dictionary.json","tlv_candidate_manifest.json"))
  names(relative)<-c("data","excel","processing","xlsx","json","manifest")
  paths<-file.path(stage,basename(relative));names(paths)<-names(relative)
  saveRDS(e$tables,paths["data"],compress="xz",version=3)
  saveRDS(e$processing,paths["processing"],compress="xz",version=3)
  tlv_assert(identical(readRDS(paths["data"]),e$tables),"Clean RDS round-trip failed")
  tlv_assert(identical(readRDS(paths["processing"]),e$processing),"Processing RDS round-trip failed")
  write_clean_workbook(e$tables, dictionary$sheets, paths[["excel"]], dictionary$json$title)
  jsonlite::write_json(dictionary$json,paths["json"],pretty=TRUE,auto_unbox=TRUE,na="null",null="null",digits=NA)
  write_dictionary(dictionary,paths["xlsx"])
  j<-jsonlite::read_json(paths["json"],simplifyVector=FALSE)
  tlv_assert(length(j$variables)==nrow(dictionary$variables),"JSON dictionary coverage failed")
  commit<-tryCatch(system2("git",c("-C",shQuote(e$root),"rev-parse","HEAD"),stdout=TRUE,stderr=TRUE),error=function(x)"unavailable")
  manifest<-list(title=dictionary$json$title,schema_version="1.0.0",dictionary_version=dictionary$json$dictionary_version,status="candidate_local_not_frozen_or_public",built_at_utc=format(Sys.time(),tz="UTC",usetz=TRUE),
    code_commit=commit[1],code_sha256=sha(file.path(e$root,"scripts/03-harmonise/clean_tlv.R")),
    dictionary_metadata_sha256=sha(file.path(e$root,"scripts/03-harmonise/dictionary_metadata.R")),
    rules_sha256=sha(file.path(e$root,"docs/data-cleaning-decisions.md")),analysis_plan_sha256=sha(file.path(e$root,"docs/analysis-plan.md")),
    renv_lock_sha256=sha(file.path(e$root,"renv.lock")),R_version=R.version.string,
    packages=setNames(lapply(needed,function(p)as.character(utils::packageVersion(p))),needed),
    command="Rscript --vanilla scripts/03-harmonise/clean_tlv.R --candidate",source_versions=lapply(names(INPUTS),function(s)
      list(season=s,raw=file.path("data/raw",INPUTS[[s]]),raw_sha256=RAW_SHA[[s]],form=file.path("instruments/xlsforms",INPUTS[[s]]),form_sha256=FORM_SHA[[s]])),
    external_choices=lapply(sort(list.files(file.path(e$root,"instruments/choice-lists"),pattern="[.]csv$",full.names=TRUE)),function(p)list(path=file.path("instruments/choice-lists",basename(p)),sha256=sha(p))),
    table_inventory=e$table_info,excel_sheet_names=as.list(dictionary$sheets),feature_coverage=e$processing$feature_coverage,validation=e$processing$validation,
    data_content_sha256=digest::digest(e$tables,algo="sha256",serialize=TRUE),dictionary_content_sha256=digest::digest(dictionary,algo="sha256",serialize=TRUE),
    outputs=lapply(names(relative)[names(relative)!="manifest"],function(n)list(path=relative[[n]],sha256=sha(paths[[n]]))),
    privacy="Local governed candidate; no publication or scientific freeze approved. Restricted processing file and raw exports stay private.")
  jsonlite::write_json(manifest,paths["manifest"],pretty=TRUE,auto_unbox=TRUE,na="null",null="null",digits=NA)
  # Recheck inputs after processing, before replacing any previous artifacts.
  for(s in names(INPUTS)) {
    tlv_assert(sha(e$inputs[[s]]$raw)==RAW_SHA[[s]]&&sha(e$inputs[[s]]$form)==FORM_SHA[[s]],"Input changed during build")
  }
  destinations<-file.path(e$root,relative)
  candidate_dir<-file.path(e$root,"outputs/clean-candidate")
  output_root<-dirname(candidate_dir)
  dir.create(output_root,showWarnings=FALSE)
  tlv_assert(identical(tolower(normalizePath(output_root,winslash="/",mustWork=TRUE)),tolower(output_root)),
    "Candidate output root does not resolve to the expected checkout path")
  dir.create(candidate_dir,showWarnings=FALSE)
  tlv_assert(identical(tolower(normalizePath(candidate_dir,winslash="/",mustWork=TRUE)),tolower(candidate_dir)),
    "Candidate destination does not resolve to the expected isolated directory")
  install_artifacts(paths,destinations,file.path(stage,"previous"))
  message("Validated local candidate: ",nrow(e$tables$field_units)," field beds; ",nrow(e$tables$germination_batches),
    " germination batches; ",length(e$tables)," linked tables; ",nrow(dictionary$variables)," dictionary variables.")
  invisible(manifest)
}

build_tlv <- function(root=TLV_ROOT,write=TRUE) {
  e<-new_state(root);message("Checking pinned sources and full questionnaire roles...");load_sources(e)
  message("Building canonical germination batches and observed timing...");build_germination(e)
  message("Building validated nested field samples...");build_samples(e)
  message("Building field descriptors, status and date features...");build_field(e)
  message("Harmonizing direct S1 and nested seed estimands...");build_seed_hierarchy(e);add_direct_s1(e)
  compare_source_calculations(e);build_choice_availability(e);build_trace_and_coverage(e);validate_build(e)
  dictionary<-dictionary_objects(e)
  if(write)publish_candidate(e,dictionary)
  invisible(list(state=e,dictionary=dictionary))
}

if(sys.nframe()==0L)build_tlv()
