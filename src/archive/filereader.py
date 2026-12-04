import tkinter as tk
import os
from pathlib import Path
from tkinter import filedialog, simpledialog, messagebox
import functions
import pandas as pd

class Columns():
    TEXT_OJ = "OJ_text"
    TEXT_EN = "EN_text"
    FILENAME = "filename"
    PAGE_NUM_OJ = "OJ_pdf_page"
    PAGE_NUM_EN = "EN_pdf_page"
    PAGE_OFFSET = "page_offset" # eg if book page 1 corresponds to pdf page 10, offset is -9

RAW_DF_COLUMNS = [Columns.TEXT_OJ, Columns.TEXT_EN, Columns.PAGE_NUM_OJ, Columns.PAGE_NUM_EN, Columns.PAGE_OFFSET]


class FileOptions():
    def __init__(self, path, pageranges, alternatingpageranges) -> None:
        self._path = path
        self._pageranges = pageranges
        self._alternatingpageranges = alternatingpageranges
    
    
    @property
    def path(self):
        if isinstance(self._path, str):
            return Path(self._path)
        return self._path
    
    @path.setter
    def path(self, value):
        self._path = value

    @property
    def pageranges(self):
        if self._pageranges == "all":
            return [functions.getFullPageRange(self.path)]
        else:
            return functions.getPageRangesFromString(self._pageranges)
    
    @pageranges.setter
    def pageranges(self, value):
        self._pageranges = value

    @property
    def alternatingpageranges(self):
        if self._alternatingpageranges == "all":
            return [functions.getFullPageRange(self.path)]
        else:
            return functions.getPageRangesFromString(self._alternatingpageranges)
    
    @alternatingpageranges.setter
    def alternatingpageranges(self, value):
        self._alternatingpageranges = value

class OptionsDialog(simpledialog.Dialog):
    def __init__(self, parent, filenames=[], title="Options"):
        self.filenames = filenames
        
        super().__init__(parent, title=title)
        
    
    def body(self, master):
        tk.Label(master, text="Enter options for each file. Page ranges are for pdf pages, inclusive. eg: 1, 5, 17-19. Enter 'all' to select all pages, or leave blank to select no pages.").pack(anchor="w")
        tk.Label(master, text="For alternating page ranges, every second page will be skipped.").pack(anchor="w")
        
        separator = tk.Frame(master, height=2, bd=1, relief="sunken")
        separator.pack(fill="x", padx=5, pady=10)

        grid_frame = tk.Frame(master)
        grid_frame.pack()
        tk.Label(grid_frame, text="Path").grid(row=0, column=0, sticky='w')
        tk.Label(grid_frame, text="Page range").grid(row=0, column=1)
        tk.Label(grid_frame, text="Alternating page range").grid(row=0, column=2)

        


        self.widgets = {}
        for num,f in enumerate(self.filenames):
            row = num+1
            self.widgets[f] = {}

            # Show filename
            filenameentry = tk.Entry(grid_frame,width=50)
            filenameentry.grid(row=row, column=0, sticky='w')
            filenameentry.insert(0, f)
            self.widgets[f]["path"] = filenameentry

            # Text entry for page range
            entry = tk.Entry(grid_frame)
            entry.grid(row=row, column=1)
            entry.insert(0, "all")
            self.widgets[f]["page range"] = entry

            # Text entry for alternating pages 
            altentry = tk.Entry(grid_frame)
            altentry.grid(row=row, column=2)
            self.widgets[f]["alternating page range"] = altentry

        separator = tk.Frame(master, height=2, bd=1, relief="sunken")
        separator.pack(fill="x", padx=5, pady=10)

        gen_options_frame = tk.Frame(master)
        gen_options_frame.pack()

        # Write to text file?
        write_var = tk.BooleanVar()
        write_cb = tk.Checkbutton(gen_options_frame, text="Write to text files?", variable=write_var)
        write_cb.grid(row=0, column=0, sticky="w")
        self.write_to_txt_var = write_var

        # Destination folder
        tk.Label(gen_options_frame, text="Destination folder").grid(row=1, column=0,sticky="w")
        dest_path = tk.Entry(gen_options_frame,width=50)
        dest_path.grid(row=1, column=1)
        dest_path.insert(0, Path(self.filenames[0]).parent)
        self.dest_path_widget = dest_path



    def apply(self):
        self.optionsdict = {}
        self.write_to_txt = self.write_to_txt_var.get()
        self.destinationfolder = Path(self.dest_path_widget.get())
        for f in self.filenames:
            pagerange, alternating = self.widgets[f]["page range"].get(), self.widgets[f]["alternating page range"].get(), 
            curr_filename = self.widgets[f]["path"].get()
            self.optionsdict[curr_filename] = FileOptions(curr_filename, pagerange, alternating) # user might change path


class MultipleFileReader():
    def __init__(self):
        self.selectedfiles = self.selectFiles()
        if self.selectedfiles:
            self.inquireOptions()
            self.df_raw = pd.DataFrame(columns=RAW_DF_COLUMNS)
            self.processFiles() 
            # self.writeToXML()

    # Opens File explorer. Returns the path names of selected files as a list.
    def selectFiles(self):
        return [f.name for f in filedialog.askopenfiles()]
    
    def inquireOptions(self):
        root = tk.Tk()
        root.withdraw() 
        dialog = OptionsDialog(root, filenames=self.selectedfiles)
        dialog.quit()

        self.write_to_txt = dialog.write_to_txt
        self.destination_folder = dialog.destinationfolder
        self.options_dict = dialog.optionsdict
        


    def processFiles(self):
        oj_data = [] # list of dataframes to concatenate
        parallel_data = []

        for f in self.options_dict:
            # Handle page ranges with monolingual OJ
            pageranges = self.options_dict[f].pageranges

            if pageranges != "none":
                file_data = [] 

                for r in pageranges:
                    text_dict = functions.getTextFromPageRange(filepath=f, pagerange=r)
                    file_data.extend(list(text_dict.items()))  # tuples of (page_num, text)

                if file_data:
                    file_df = pd.DataFrame(file_data, columns=[Columns.PAGE_NUM_OJ, Columns.TEXT_OJ])
                    file_df[Columns.FILENAME] = Path(f).stem 
                    oj_data.append(file_df) 
            
            # Handle page ranges with alternating OJ/EN text
            pageranges = self.options_dict[f].alternatingpageranges
            if pageranges != "none":
                file_data = [] 
                for r in pageranges:
                    oj_dict = functions.getTextFromPageRange(filepath=f, pagerange=r, alternating=True)
                    eng_dict = functions.getTextFromPageRange(filepath=f, pagerange=(r[0]+1, r[1]), alternating=True)

                    for (oj_pagenum, oj_text_content), (eng_pagenum, eng_text_content) in zip(oj_dict.items(), eng_dict.items()):
                        file_data.append((oj_pagenum, oj_text_content, eng_pagenum, eng_text_content))

                if file_data:
                    file_df = pd.DataFrame(file_data, columns=[Columns.PAGE_NUM_OJ, Columns.TEXT_OJ, Columns.PAGE_NUM_EN, Columns.TEXT_EN])
                    file_df[Columns.FILENAME] = Path(f).stem 
                    parallel_data.append(file_df) 


        for df_list in [oj_data, parallel_data]:
            if df_list:
                to_concat = pd.concat(df_list, ignore_index=True) 
                self.df_raw = pd.concat([self.df_raw, to_concat], ignore_index=True)

        self.getOjibweWordCount()
        # print(self.df_raw)
        # self.df_raw.to_csv("output.csv", encoding='utf-8', index=False)
        # self.writeToTextFiles()


    def getOjibweWordCount(self):
        print("\nWord counts: \n")
        print(self.df_raw.groupby(Columns.FILENAME)[Columns.TEXT_OJ].apply(lambda x: x.apply(functions.word_count).sum()).reset_index())

    def writeToTextFiles(self):

        # Create the directory if it doesn't exist
        # dest = self.destination_folder
        # dest.mkdir(parents=True, exist_ok=True)


        self.df_raw.groupby(Columns.FILENAME).apply(lambda x: x.apply(write_dataframe_to_txt, axis=1))
        # for f in self.processed:
        #     basename = Path(f).stem
        #     textfile_path = dest / (basename + ".txt")
        #     print(f"{f}:    Word count: {functions.getWordCounts(self.processed[f])}")

        #     if self.write_to_txt:
        #         functions.makeFile(self.processed[f], textfile_path)
    




def write_dataframe_to_txt(var):
    print(var[Columns.PAGE_NUM_OJ])
    
